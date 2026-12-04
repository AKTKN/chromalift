// SPDX-License-Identifier: Apache-2.0

#pragma once

#include "decoder/baseline.h"
#include "dem/model.h"

namespace chromalift {

struct LeeSharedSelection {
    std::optional<std::size_t> color;
    std::array<std::optional<double>, 3> weights;
    std::array<double, 3> stage1_scales{};
    std::array<double, 3> stage2_scales{};
    std::array<Candidate, 2> selected{};
    std::array<std::vector<ColorAttempt>, 2> attempts;
    std::size_t stage2_calls = 0;
};

// Ordinary matching only. The compiled model must outlive the workspace.
class LeeSharedDecoder final {
public:
    explicit LeeSharedDecoder(const CompiledModel& model);
    ~LeeSharedDecoder();

    LeeSharedSelection decode(std::span<const std::uint8_t> syndrome, bool trace);
    std::pair<std::size_t, std::size_t> workspace_builds() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace chromalift
