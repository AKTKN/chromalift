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

std::optional<Candidate> decode_sector(SectorDecoder& decoder, std::span<const std::uint8_t> syndrome,
                                       std::uint64_t shot_id, SectorTrace* trace) {
    std::optional<Candidate> best;
    for (std::size_t color = 0; color < 3; ++color) {
        for (auto& attempt : decoder.generate_ensemble(color, syndrome, shot_id)) {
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

std::optional<Candidate> decode_relift(SectorDecoder& decoder,
                                       const std::array<ColorDecomposition, 3>& colors,
                                       const ReliftPolicy& policy, std::span<const std::uint8_t> syndrome,
                                       std::uint64_t shot_id, SectorTrace* trace) {
    ReliftOperator relift(decoder, colors, syndrome);
    std::vector<Candidate> seeds;
    for (std::size_t color = 0; color < colors.size(); ++color) {
        auto attempts = decoder.generate_ensemble(color, syndrome, shot_id);
        relift.remember(attempts);
        for (auto& attempt : attempts) {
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
    auto search = search_relift(std::move(seeds), policy, relift, trace != nullptr);
    if (search.beam.empty()) {
        return std::nullopt;
    }
    if (!trace) {
        return std::move(search.beam.front());
    }
    trace->selected_color = search.beam.front().color;
    trace->selected_member = search.beam.front().member;
    trace->search = std::move(search);
    trace->relift = relift.stats();
    return trace->search.beam.front();
}

}  // namespace

Decoder::Decoder(std::shared_ptr<const CompiledModel> model, PerturbationConfig perturbation, ReliftPolicy relift)
    : model_(require_model(std::move(model))),
      perturbation_(perturbation),
      relift_(relift),
      sectors_{SectorDecoder(model_->projection.sectors[0], model_->colors[0], perturbation_),
               SectorDecoder(model_->projection.sectors[1], model_->colors[1], perturbation_)} {
    if (relift_.beam_width == 0) {
        throw std::invalid_argument("Beam width must be positive");
    }
}

std::pair<std::size_t, std::size_t> Decoder::workspace_builds() const {
    const std::lock_guard lock(mutex_);
    const auto [x1, x2] = sectors_[0].workspace_builds();
    const auto [z1, z2] = sectors_[1].workspace_builds();
    return {x1 + z1, x2 + z2};
}

DecodeResult Decoder::decode_batch(std::span<const std::uint8_t> samples,
                                   std::span<const std::int64_t> shot_ids, bool trace) {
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
    std::vector<std::uint8_t> syndrome;
    for (std::size_t row = 0; row < shots; ++row) {
        for (std::size_t sector = 0; sector < sectors_.size(); ++sector) {
            const auto& projected = model_->projection.sectors[sector];
            if (projected.detector_ids.empty() && projected.variables.empty()) {
                continue;
            }
            syndrome.clear();
            for (auto detector : projected.detector_ids) {
                syndrome.push_back(samples[row * num_detectors + detector]);
            }
            auto* sector_trace = trace ? &result.traces[row].sectors[sector] : nullptr;
            const auto shot_id = static_cast<std::uint64_t>(shot_ids[row]);
            const auto best = relift_.relift_depth == 0
                ? decode_sector(sectors_[sector], syndrome, shot_id, sector_trace)
                : decode_relift(sectors_[sector], model_->colors[sector], relift_, syndrome, shot_id, sector_trace);
            if (!best) {
                const auto* basis = projected.basis == Basis::X ? "X" : "Z";
                throw std::invalid_argument("No valid CSS correction for batch row " + std::to_string(row) +
                                            " in the " + basis + " sector");
            }
            for (auto observable : best->observables) {
                result.predictions[row * num_observables + observable] = 1;
            }
            if (trace) {
                result.traces[row].css_score += best->css_score;
            }
        }
    }
    return result;
}

}  // namespace chromalift
