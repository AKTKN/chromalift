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

namespace chromalift {

struct SectorTrace {
    std::size_t selected_color = kNoIndex;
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
    explicit Decoder(std::shared_ptr<const CompiledModel> model);

    const CompiledModel& model() const { return *model_; }
    DecodeResult decode_batch(std::size_t shots, std::span<const std::uint8_t> samples, bool trace);

private:
    const std::shared_ptr<const CompiledModel> model_;
    std::array<SectorDecoder, 2> sectors_;
    std::mutex mutex_;
};

}  // namespace chromalift
