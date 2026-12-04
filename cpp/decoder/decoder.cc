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
                                       SectorTrace* trace) {
    std::optional<Candidate> best;
    for (std::size_t color = 0; color < 3; ++color) {
        auto attempt = decoder.generate(color, syndrome);
        if (attempt.candidate && (!best || better_candidate(*attempt.candidate, *best))) {
            best = trace ? attempt.candidate : std::move(attempt.candidate);
        }
        if (trace) {
            trace->attempts.push_back(std::move(attempt));
        }
    }
    if (trace && best) {
        trace->selected_color = best->color;
    }
    return best;
}

}  // namespace

Decoder::Decoder(std::shared_ptr<const CompiledModel> model)
    : model_(require_model(std::move(model))),
      sectors_{SectorDecoder(model_->projection.sectors[0], model_->colors[0]),
               SectorDecoder(model_->projection.sectors[1], model_->colors[1])} {}

DecodeResult Decoder::decode_batch(std::size_t shots, std::span<const std::uint8_t> samples, bool trace) {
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
            const auto best = decode_sector(sectors_[sector], syndrome, sector_trace);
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
