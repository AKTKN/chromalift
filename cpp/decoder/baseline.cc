// SPDX-License-Identifier: Apache-2.0

#include "decoder/baseline.h"

#include <algorithm>
#include <functional>
#include <limits>
#include <stdexcept>
#include <tuple>
#include <utility>

#include "matching/prior_matching.h"

namespace chromalift {
namespace {

std::vector<ParityPrior> copy_conditional_priors(const SectorProjection& sector,
                                                 std::span<const ParityPrior> conditional_priors) {
    if (conditional_priors.empty()) {
        return {};
    }
    if (conditional_priors.size() != sector.variables.size()) {
        throw std::invalid_argument("Expected one conditional prior per CSS source");
    }
    return {conditional_priors.begin(), conditional_priors.end()};
}

const ParityPrior& source_prior(const SectorProjection& sector, const std::vector<ParityPrior>& conditional_priors,
                                std::size_t source) {
    return conditional_priors.empty() ? sector.variables.at(source).prior : conditional_priors.at(source);
}

std::vector<ParityPrior> reweight_restriction(const ColorDecomposition& color,
                                              const std::vector<ParityPrior>& conditional_priors) {
    if (conditional_priors.empty()) {
        return {};
    }
    std::vector<ParityPrior> priors(color.stage1_sources.size());
    for (std::size_t edge = 0; edge < priors.size(); ++edge) {
        for (const auto source : color.stage1_sources[edge]) {
            priors[edge].add(conditional_priors.at(source));
        }
    }
    return priors;
}

PriorMatcher make_lift_matcher(const SectorProjection& sector, const ColorDecomposition& color,
                               const std::vector<ParityPrior>& conditional_priors) {
    std::vector<ParityPrior> priors;
    priors.reserve(color.stage2_to_source.size());
    for (const auto source : color.stage2_to_source) {
        priors.push_back(source_prior(sector, conditional_priors, source));
    }
    return PriorMatcher(color.stage2_topology, priors);
}

bool excludes_fixed_source(const SectorProjection& sector, const ColorDecomposition& color,
                           const std::vector<ParityPrior>& conditional_priors) {
    for (std::size_t source = 0; source < sector.variables.size(); ++source) {
        const auto& prior = source_prior(sector, conditional_priors, source);
        if (prior.minority == 0 && prior.inverted && color.source_to_stage2.at(source) == kNoIndex) {
            return true;
        }
    }
    return false;
}

struct ColorWorkspace {
    ColorWorkspace(const SectorProjection& sector, const ColorDecomposition& color,
                   const std::vector<ParityPrior>& conditional_priors)
        : model(color), conditional_stage1_priors(reweight_restriction(color, conditional_priors)),
          restriction(color.stage1_topology, restriction_priors()),
          lift(make_lift_matcher(sector, color, conditional_priors)),
          excludes_fixed(excludes_fixed_source(sector, color, conditional_priors)) {
        const auto detector_count = sector.detector_ids.size();
        const auto valid_detector = [detector_count](std::size_t row) { return row < detector_count; };
        if (color.stage1_topology->num_nodes() != color.restriction_detector_ids.size() ||
            color.stage2_topology->num_nodes() != color.lift_detector_ids.size() + color.stage1_priors.size() ||
            !std::ranges::all_of(color.restriction_detector_ids, valid_detector) ||
            !std::ranges::all_of(color.lift_detector_ids, valid_detector)) {
            throw std::invalid_argument("Color row maps must match the sector syndrome and stage graphs");
        }
    }

    std::span<const ParityPrior> restriction_priors() const {
        return conditional_stage1_priors.empty() ? model.stage1_priors : conditional_stage1_priors;
    }

    const ColorDecomposition& model;
    const std::vector<ParityPrior> conditional_stage1_priors;
    PriorMatcher restriction;
    PriorMatcher lift;
    bool excludes_fixed;
};

void sort_xor(std::vector<std::size_t>& indices) {
    std::ranges::sort(indices);
    std::size_t kept = 0;
    for (std::size_t first = 0; first < indices.size();) {
        std::size_t end = first + 1;
        while (end < indices.size() && indices[end] == indices[first]) {
            ++end;
        }
        if ((end - first) % 2 != 0) {
            indices[kept++] = indices[first];
        }
        first = end;
    }
    indices.resize(kept);
}

}  // namespace

bool better_candidate(const Candidate& first, const Candidate& second) {
    return std::tie(first.css_score, first.support, first.color, first.member, first.relift_depth) <
           std::tie(second.css_score, second.support, second.color, second.member, second.relift_depth);
}

struct SectorDecoder::Impl {
    Impl(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors,
         PerturbationConfig perturbation, std::span<const ParityPrior> conditional_priors)
        : sector_(sector), perturbation_(perturbation), effective_members_(perturbation.effective_members()),
          conditional_priors_(copy_conditional_priors(sector, conditional_priors)),
          colors_{ColorWorkspace(sector, colors[0], conditional_priors_),
                  ColorWorkspace(sector, colors[1], conditional_priors_),
                  ColorWorkspace(sector, colors[2], conditional_priors_)},
          restriction_residual_(sector.detector_ids.size()) {
        for (std::size_t color = 0; color < colors_.size(); ++color) {
            if (colors_[color].model.color != color) {
                throw std::invalid_argument("Expected color decompositions in red, green, blue order");
            }
            if (effective_members_ > 1) {
                validate_stage1_perturbation(colors_[color].restriction_priors(), perturbation_.alpha);
            }
        }
        css_weights_.reserve(sector.variables.size());
        for (std::size_t source = 0; source < sector.variables.size(); ++source) {
            const auto weight = source_prior(sector, conditional_priors_, source).log_odds();
            if (weight == -std::numeric_limits<double>::infinity()) {
                fixed_ones_.push_back(source);
                css_weights_.push_back(0.0);
            } else {
                css_weights_.push_back(weight);
            }
        }
    }

    void validate_syndrome(std::span<const std::uint8_t> syndrome) const {
        if (syndrome.size() != sector_.detector_ids.size() || std::ranges::any_of(syndrome, [](auto bit) {
                return bit > 1;
            })) {
            throw std::invalid_argument("Expected a binary syndrome in sector detector order");
        }
    }

    ColorWorkspace& validate_input(std::size_t color, std::span<const std::uint8_t> syndrome) {
        if (color >= colors_.size()) {
            throw std::invalid_argument("Color must be red, green or blue (0..2)");
        }
        validate_syndrome(syndrome);
        return colors_[color];
    }

    void set_odd_rows(std::span<const std::uint8_t> syndrome, std::span<const std::size_t> detector_ids,
                      std::vector<std::size_t>& odd_rows) {
        odd_rows.clear();
        for (std::size_t row = 0; row < detector_ids.size(); ++row) {
            if (syndrome[detector_ids[row]] != 0) {
                odd_rows.push_back(row);
            }
        }
    }

    const char* score_support(Candidate& candidate, std::span<const std::uint8_t> syndrome) {
        for (const auto source : fixed_ones_) {
            if (!std::ranges::binary_search(candidate.support, source)) {
                return "Stage 2 omitted a fixed CSS source";
            }
        }

        verification_residual_.assign(syndrome.begin(), syndrome.end());
        for (const auto source : candidate.support) {
            const auto& variable = sector_.variables.at(source);
            const double weight = css_weights_.at(source);
            if (weight == std::numeric_limits<double>::infinity()) {
                return "Stage 2 selected an impossible CSS source";
            }
            candidate.css_score += weight;
            for (const auto detector : variable.detectors) {
                verification_residual_.at(detector) ^= 1;
            }
            candidate.observables.insert(candidate.observables.end(),
                                         variable.observables.begin(), variable.observables.end());
        }
        if (std::ranges::any_of(verification_residual_, [](auto bit) { return bit != 0; })) {
            return "Stage 2 correction does not reproduce the full sector syndrome";
        }
        sort_xor(candidate.observables);
        return nullptr;
    }

    Candidate reconstruct(const ColorDecomposition& color, std::span<const std::uint8_t> syndrome,
                          const MatchingResult& match) {
        Candidate candidate{{}, {}, 0.0, color.color, match.quantized_weight};
        candidate.support.reserve(match.edge_ids.size());
        for (const auto id : match.edge_ids) {
            candidate.support.push_back(color.stage2_to_source.at(id));
        }
        std::ranges::sort(candidate.support);
        if (std::ranges::adjacent_find(candidate.support) != candidate.support.end()) {
            throw std::logic_error("Stage 2 produced repeated CSS sources");
        }
        if (const auto* error = score_support(candidate, syndrome)) {
            throw std::logic_error(error);
        }
        return candidate;
    }

    std::optional<Candidate> rescore(const Candidate& seed, std::span<const std::uint8_t> syndrome) {
        validate_syndrome(syndrome);
        const auto& support = seed.support;
        if ((!support.empty() && support.back() >= sector_.variables.size()) ||
            std::ranges::adjacent_find(support, std::greater_equal<>()) != support.end()) {
            throw std::invalid_argument("Expected sorted unique CSS source IDs in range for rescoring");
        }
        Candidate candidate{support, {}, 0.0, seed.color, 0, seed.member, seed.relift_depth, true};
        if (score_support(candidate, syndrome)) {
            return std::nullopt;
        }
        return candidate;
    }

    std::optional<Candidate> solve_lift(ColorWorkspace& work, std::span<const std::uint8_t> syndrome,
                                        std::span<const std::size_t> restriction_edges) {
        if (work.excludes_fixed) {
            return std::nullopt;
        }
        const auto& color = work.model;
        set_odd_rows(syndrome, color.lift_detector_ids, lift_odd_rows_);
        const auto virtual_start = color.lift_detector_ids.size();
        for (const auto edge : restriction_edges) {
            lift_odd_rows_.push_back(virtual_start + edge);
        }
        const auto match = work.lift.solve(lift_odd_rows_);
        if (!match.feasible) {
            return std::nullopt;
        }
        return reconstruct(color, syndrome, match);
    }

    ColorAttempt generate_member(ColorWorkspace& work, std::span<const std::uint8_t> syndrome,
                                 std::size_t member) {
        ColorAttempt attempt;
        attempt.color = work.model.color;
        attempt.member = member;
        auto match = work.restriction.solve(restriction_odd_rows_);
        if (!match.feasible) {
            return attempt;
        }
        attempt.restriction_feasible = true;
        attempt.restriction_weight = match.quantized_weight;
        attempt.restriction_edges = std::move(match.edge_ids);
        attempt.lift_called = !work.excludes_fixed;
        attempt.candidate = solve_lift(work, syndrome, attempt.restriction_edges);
        if (attempt.candidate) {
            attempt.candidate->member = member;
        }
        return attempt;
    }

    ColorAttempt generate(std::size_t color, std::span<const std::uint8_t> syndrome) {
        auto& work = validate_input(color, syndrome);
        work.restriction.restore_base_weights();
        set_odd_rows(syndrome, work.model.restriction_detector_ids, restriction_odd_rows_);
        return generate_member(work, syndrome, 0);
    }

    std::vector<ColorAttempt> generate_ensemble(std::size_t color, std::span<const std::uint8_t> syndrome,
                                               std::uint64_t shot_id) {
        auto& work = validate_input(color, syndrome);
        work.restriction.restore_base_weights();
        set_odd_rows(syndrome, work.model.restriction_detector_ids, restriction_odd_rows_);
        std::vector<ColorAttempt> attempts;
        attempts.reserve(effective_members_);
        attempts.push_back(generate_member(work, syndrome, 0));
        if (effective_members_ == 1) {
            return attempts;
        }

        const auto stream = 3 * static_cast<std::uint64_t>(sector_.basis) + color;
        auto generator = stage1_generator(perturbation_.seed, shot_id, stream);
        for (std::size_t member = 1; member < effective_members_; ++member) {
            sample_stage1_weights(work.restriction_priors(), perturbation_.alpha, generator, active_weights_);
            work.restriction.set_active_weights(active_weights_);
            attempts.push_back(generate_member(work, syndrome, member));
        }
        return attempts;
    }

    std::pair<std::size_t, std::size_t> workspace_builds() const {
        std::pair<std::size_t, std::size_t> builds{};
        for (const auto& work : colors_) {
            builds.first += work.restriction.workspace_builds();
            builds.second += work.lift.workspace_builds();
        }
        return builds;
    }

    std::optional<Candidate> lift(std::size_t color, std::span<const std::uint8_t> syndrome,
                                  std::span<const std::size_t> restriction_edges) {
        auto& work = validate_input(color, syndrome);
        const auto& model = work.model;
        const auto& edges = model.stage1_topology->edges();
        if ((!restriction_edges.empty() && restriction_edges.back() >= edges.size()) ||
            std::adjacent_find(restriction_edges.begin(), restriction_edges.end(), std::greater_equal<>()) !=
                restriction_edges.end()) {
            throw std::invalid_argument("Expected sorted unique Stage 1 edge IDs in range");
        }
        const auto& rows = model.restriction_detector_ids;
        for (std::size_t row = 0; row < rows.size(); ++row) {
            restriction_residual_[row] = syndrome[rows[row]];
        }
        for (const auto edge : restriction_edges) {
            const auto [first, second] = edges[edge];
            if (first != kBoundary) {
                restriction_residual_[first] ^= 1;
            }
            if (second != kBoundary) {
                restriction_residual_[second] ^= 1;
            }
        }
        if (std::ranges::any_of(std::span(restriction_residual_).first(rows.size()), [](auto bit) {
                return bit != 0;
            })) {
            return std::nullopt;
        }
        return solve_lift(work, syndrome, restriction_edges);
    }

    const SectorProjection& sector_;
    PerturbationConfig perturbation_;
    std::size_t effective_members_;
    const std::vector<ParityPrior> conditional_priors_;
    std::array<ColorWorkspace, 3> colors_;
    std::vector<double> css_weights_;
    std::vector<std::size_t> fixed_ones_;
    std::vector<std::size_t> restriction_odd_rows_;
    std::vector<std::size_t> lift_odd_rows_;
    std::vector<double> active_weights_;
    std::vector<std::uint8_t> restriction_residual_;
    std::vector<std::uint8_t> verification_residual_;
};

SectorDecoder::SectorDecoder(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors,
                             PerturbationConfig perturbation, std::span<const ParityPrior> conditional_priors)
    : impl_(std::make_unique<Impl>(sector, colors, perturbation, conditional_priors)) {}

SectorDecoder::~SectorDecoder() = default;

ColorAttempt SectorDecoder::generate(std::size_t color, std::span<const std::uint8_t> syndrome) {
    return impl_->generate(color, syndrome);
}

std::vector<ColorAttempt> SectorDecoder::generate_ensemble(std::size_t color,
                                                          std::span<const std::uint8_t> syndrome,
                                                          std::uint64_t shot_id) {
    return impl_->generate_ensemble(color, syndrome, shot_id);
}

std::optional<Candidate> SectorDecoder::lift(std::size_t color, std::span<const std::uint8_t> syndrome,
                                             std::span<const std::size_t> restriction_edges) {
    return impl_->lift(color, syndrome, restriction_edges);
}

std::optional<Candidate> SectorDecoder::rescore(const Candidate& seed, std::span<const std::uint8_t> syndrome) {
    return impl_->rescore(seed, syndrome);
}

std::pair<std::size_t, std::size_t> SectorDecoder::workspace_builds() const {
    return impl_->workspace_builds();
}

}  // namespace chromalift
