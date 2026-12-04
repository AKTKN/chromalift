// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstdint>
#include <memory>
#include <mutex>
#include <span>
#include <vector>

#include "decoder/baseline.h"
#include "dem/model.h"
#include "search/perturbation.h"

namespace chromalift {

struct SectorTrace {
    std::size_t selected_color = kNoIndex;
    std::size_t selected_member = kNoIndex;
    std::vector<ColorAttempt> attempts;
};

struct ShotTrace {
    double css_score = 0.0;
    std::array<SectorTrace, 2> sectors;
};

struct DecodeResult {
    std::vector<std::uint8_t> predictions;
    std::vector<ShotTrace> traces;
};

class Decoder final {
public:
    Decoder(std::shared_ptr<const CompiledModel> model, PerturbationConfig perturbation);

    const CompiledModel& model() const { return *model_; }
    const PerturbationConfig& perturbation() const { return perturbation_; }
    std::pair<std::size_t, std::size_t> workspace_builds() const;
    DecodeResult decode_batch(std::span<const std::uint8_t> samples, std::span<const std::int64_t> shot_ids, bool trace);

private:
    const std::shared_ptr<const CompiledModel> model_;
    const PerturbationConfig perturbation_;
    std::array<SectorDecoder, 2> sectors_;
    mutable std::mutex mutex_;
};

}  // namespace chromalift
