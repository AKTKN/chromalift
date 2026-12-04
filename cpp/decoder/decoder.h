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
#include "search/beam.h"
#include "search/perturbation.h"

namespace chromalift {

struct SectorTrace {
    std::size_t selected_color = kNoIndex;
    std::size_t selected_member = kNoIndex;
    std::vector<ColorAttempt> attempts;
    ReliftSearch search;
    ReliftStats relift;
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
    Decoder(std::shared_ptr<const CompiledModel> model, PerturbationConfig perturbation, ReliftPolicy relift);

    const CompiledModel& model() const { return *model_; }
    const PerturbationConfig& perturbation() const { return perturbation_; }
    const ReliftPolicy& relift() const { return relift_; }
    std::pair<std::size_t, std::size_t> workspace_builds() const;
    DecodeResult decode_batch(std::span<const std::uint8_t> samples, std::span<const std::int64_t> shot_ids, bool trace);

private:
    const std::shared_ptr<const CompiledModel> model_;
    const PerturbationConfig perturbation_;
    const ReliftPolicy relift_;
    std::array<SectorDecoder, 2> sectors_;
    mutable std::mutex mutex_;
};

}  // namespace chromalift
