// SPDX-License-Identifier: Apache-2.0

#include "decoder/decoder.h"

#include <algorithm>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>

namespace chromalift {
namespace {

std::shared_ptr<const CompiledModel> require_model(std::shared_ptr<const CompiledModel> model) {
    if (!model) {
        throw std::invalid_argument("A compiled model is required");
    }
    return model;
}

void count_attempt(ShotMetrics* metrics, const ColorAttempt& attempt) {
    if (metrics) {
        ++metrics->stage1_calls;
        metrics->stage2_calls += attempt.lift_called;
    }
}

std::optional<Candidate> decode_sector(SectorDecoder& decoder, std::span<const std::uint8_t> syndrome,
                                       std::uint64_t shot_id, SectorTrace* trace, ShotMetrics* metrics) {
    std::optional<Candidate> best;
    for (std::size_t color = 0; color < 3; ++color) {
        for (auto& attempt : decoder.generate_ensemble(color, syndrome, shot_id)) {
            count_attempt(metrics, attempt);
            if (attempt.candidate && (!best || better_candidate(*attempt.candidate, *best))) {
                best = trace ? attempt.candidate : std::move(attempt.candidate);
            }
            if (trace) {
                trace->attempts.push_back(std::move(attempt));
            }
        }
    }
    if (trace && best) {
        trace->selected_color = best->color;
        trace->selected_member = best->member;
    }
    return best;
}

std::vector<Candidate> decode_sector_beam(SectorDecoder& decoder,
                                          const std::array<ColorDecomposition, 3>& colors,
                                          const ReliftPolicy& policy, std::span<const std::uint8_t> syndrome,
                                          std::uint64_t shot_id, SectorTrace* trace, ShotMetrics* metrics) {
    std::optional<ReliftOperator> relift;
    if (policy.relift_depth > 0) {
        relift.emplace(decoder, colors, syndrome);
    }
    std::vector<Candidate> seeds;
    for (std::size_t color = 0; color < colors.size(); ++color) {
        auto attempts = decoder.generate_ensemble(color, syndrome, shot_id);
        if (relift) {
            relift->remember(attempts);
        }
        for (auto& attempt : attempts) {
            count_attempt(metrics, attempt);
            if (attempt.candidate) {
                if (trace) {
                    seeds.push_back(*attempt.candidate);
                } else {
                    seeds.push_back(std::move(*attempt.candidate));
                }
            }
            if (trace) {
                trace->attempts.push_back(std::move(attempt));
            }
        }
    }
    auto search = relift ? search_relift(std::move(seeds), policy, *relift, trace != nullptr)
                         : ReliftSearch{top_beam(std::move(seeds), policy.beam_width), 0, {}};
    const ReliftStats relift_stats = relift ? relift->stats() : ReliftStats{};
    if (metrics) {
        metrics->stage2_calls += relift_stats.calls;
        metrics->relift_iterations += search.iterations;
        metrics->relift_cache_hits += relift_stats.cache_hits;
    }
    if (trace && !search.beam.empty()) {
        trace->selected_color = search.beam.front().color;
        trace->selected_member = search.beam.front().member;
        trace->search = search;
        trace->relift = relift_stats;
    }
    return std::move(search.beam);
}

}  // namespace

Decoder::Decoder(std::shared_ptr<const CompiledModel> model, PerturbationConfig perturbation, ReliftPolicy relift,
                 FinalScore final_score, JointPolicy joint, ColorSelection color_selection)
    : model_(require_model(std::move(model))),
      perturbation_(perturbation),
      relift_(relift),
      final_score_(final_score),
      joint_(joint),
      color_selection_(color_selection) {
    if (relift_.beam_width == 0) {
        throw std::invalid_argument("Beam width must be positive");
    }
    if (joint_.correlation_beam_width == 0) {
        throw std::invalid_argument("Correlation beam width must be positive");
    }
    if (color_selection_ == ColorSelection::LeeShared &&
        (final_score_ != FinalScore::CssBase || perturbation_.ensemble_size != 1 ||
         relift_.relift_depth != 0 || joint_.correlation_rounds != 0)) {
        throw std::invalid_argument(
            "lee_shared requires final_score=css_base, ensemble_size=1, relift_depth=0 and correlation_rounds=0");
    }
    switch (final_score_) {
        case FinalScore::CssBase:
            if (joint_.correlation_rounds > 0) {
                throw std::invalid_argument("css_base requires correlation_rounds=0");
            }
            break;
        case FinalScore::GlobalFaultMwe:
            joint_scorer_ = std::make_unique<JointScorer>(*model_);
            if (joint_.correlation_rounds > 0) {
                conditional_priors_ = std::make_unique<const ConditionalPriorEngine>(*model_);
            }
            break;
        default:
            throw std::invalid_argument("Unknown final score");
    }
    switch (color_selection_) {
        case ColorSelection::Independent:
            for (std::size_t sector = 0; sector < sectors_.size(); ++sector) {
                sectors_[sector].emplace(model_->projection.sectors[sector], model_->colors[sector], perturbation_);
            }
            break;
        case ColorSelection::LeeShared:
            perturbation_.effective_members();
            lee_shared_.emplace(*model_);
            break;
        default:
            throw std::invalid_argument("Unknown color selection");
    }
}

std::pair<std::size_t, std::size_t> Decoder::workspace_builds() const {
    const std::lock_guard lock(mutex_);
    if (lee_shared_) {
        return lee_shared_->workspace_builds();
    }
    const auto [x1, x2] = sectors_[0]->workspace_builds();
    const auto [z1, z2] = sectors_[1]->workspace_builds();
    return {x1 + z1, x2 + z2};
}

double Decoder::joint_weight_scale() const {
    if (!joint_scorer_) {
        throw std::logic_error("The CSS scoring mode has no raw-fault weight scale");
    }
    return joint_scorer_->weight_scale();
}

DecodeResult Decoder::decode_batch(std::span<const std::uint8_t> samples,
                                   std::span<const std::int64_t> shot_ids, bool trace, bool capture_metrics) {
    const auto shots = shot_ids.size();
    const auto num_detectors = model_->raw.detectors.size();
    const auto num_observables = model_->raw.observable_bases.size();
    if ((num_detectors && shots > std::numeric_limits<std::size_t>::max() / num_detectors) ||
        (num_observables && shots > std::numeric_limits<std::size_t>::max() / num_observables)) {
        throw std::invalid_argument("Detector batch dimensions exceed the supported range");
    }
    if (samples.size() != shots * num_detectors ||
        std::ranges::any_of(samples, [](auto sample) { return sample > 1; })) {
        throw std::invalid_argument("Expected a binary detector batch in original detector order");
    }
    if (std::ranges::any_of(shot_ids, [](auto id) { return id < 0; })) {
        throw std::invalid_argument("Shot IDs must be nonnegative");
    }

    const std::lock_guard lock(mutex_);
    DecodeResult result;
    result.predictions.resize(shots * num_observables);
    if (trace) {
        result.traces.resize(shots);
    }
    if (capture_metrics) {
        result.metrics.resize(shots);
    }
    std::array<std::vector<std::uint8_t>, 2> syndromes;
    for (std::size_t row = 0; row < shots; ++row) {
        const auto raw_syndrome = samples.subspan(row * num_detectors, num_detectors);
        auto* shot_trace = trace ? &result.traces[row] : nullptr;
        auto* metrics = capture_metrics ? &result.metrics[row] : nullptr;
        const auto shot_id = static_cast<std::uint64_t>(shot_ids[row]);
        std::array<std::vector<Candidate>, 2> initial;
        const auto predict = [&](std::span<const std::size_t> observables) {
            for (auto observable : observables) {
                result.predictions[row * num_observables + observable] = 1;
            }
        };
        if (lee_shared_) {
            auto shared = lee_shared_->decode(raw_syndrome, trace);
            if (!shared.color) {
                throw std::invalid_argument("No feasible shared-color CSS correction for batch row " +
                                            std::to_string(row));
            }
            double css_score = 0.0;
            for (std::size_t sector = 0; sector < shared.selected.size(); ++sector) {
                const auto& candidate = shared.selected[sector];
                predict(candidate.observables);
                css_score += candidate.css_score;
                if (shot_trace && !shared.attempts[sector].empty()) {
                    auto& sector_trace = shot_trace->sectors[sector];
                    sector_trace.selected_color = *shared.color;
                    sector_trace.selected_member = 0;
                    sector_trace.attempts = std::move(shared.attempts[sector]);
                }
            }
            if (shot_trace) {
                shot_trace->css_score = css_score;
                shot_trace->lee_shared = LeeSharedTrace{*shared.color, shared.weights, shared.stage1_scales,
                                                       shared.stage2_scales, shared.stage2_calls};
            }
            if (metrics) {
                metrics->score = css_score;
                metrics->stage1_calls = shared.weights.size();
                metrics->stage2_calls = shared.stage2_calls;
            }
            continue;
        }
        for (std::size_t sector = 0; sector < sectors_.size(); ++sector) {
            const auto& projected = model_->projection.sectors[sector];
            if (projected.detector_ids.empty() && projected.variables.empty()) {
                if (joint_scorer_) {
                    initial[sector].push_back(Candidate{});
                    if (shot_trace) {
                        shot_trace->sectors[sector].search.beam = initial[sector];
                    }
                }
                continue;
            }
            auto& syndrome = syndromes[sector];
            syndrome.clear();
            for (auto detector : projected.detector_ids) {
                syndrome.push_back(raw_syndrome[detector]);
            }
            auto* sector_trace = shot_trace ? &shot_trace->sectors[sector] : nullptr;
            if (joint_scorer_) {
                auto& beam = initial[sector];
                beam = decode_sector_beam(*sectors_[sector], model_->colors[sector], relift_, syndrome,
                                          shot_id, sector_trace, metrics);
                if (shot_trace && !beam.empty()) {
                    shot_trace->css_score += beam.front().css_score;
                }
                continue;
            }
            std::optional<Candidate> best;
            if (relift_.relift_depth == 0) {
                best = decode_sector(*sectors_[sector], syndrome, shot_id, sector_trace, metrics);
            } else {
                auto beam = decode_sector_beam(*sectors_[sector], model_->colors[sector], relift_, syndrome,
                                               shot_id, sector_trace, metrics);
                if (!beam.empty()) {
                    best = std::move(beam.front());
                }
            }
            if (!best) {
                const auto* basis = projected.basis == Basis::X ? "X" : "Z";
                throw std::invalid_argument("No valid CSS correction for batch row " + std::to_string(row) +
                                            " in the " + basis + " sector");
            }
            predict(best->observables);
            if (shot_trace) {
                shot_trace->css_score += best->css_score;
            }
            if (metrics) {
                metrics->score += best->css_score;
            }
        }
        if (joint_scorer_) {
            auto joint = search_joint(*model_, *joint_scorer_, conditional_priors_.get(), initial,
                                      syndromes, raw_syndrome, relift_, joint_, trace);
            if (joint.beam.empty()) {
                throw NoFeasiblePairError("No feasible raw fault pair for batch row " + std::to_string(row) +
                                          " (shot ID " + std::to_string(shot_id) + ")");
            }
            predict(joint.beam.front().score.observables);
            if (metrics) {
                const auto& stats = joint.stats;
                metrics->score = joint.beam.front().score.score;
                metrics->stage1_calls += stats.conditional_stage1_calls;
                metrics->stage2_calls += stats.conditional_stage2_calls;
                metrics->relift_iterations += stats.conditional_relift_iterations;
                metrics->relift_cache_hits += stats.conditional_relift_cache_hits;
                metrics->correlation_calls = stats.contexts;
                metrics->joint_score_calls = stats.score_calls;
                metrics->joint_score_cache_hits = stats.cache_hits;
                metrics->infeasible_pairs = stats.infeasible_pairs;
                metrics->retained_joint_pairs = joint.beam.size();
            }
            if (shot_trace) {
                shot_trace->joint = std::move(joint);
            }
        }
    }
    return result;
}

}  // namespace chromalift
