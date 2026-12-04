// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <span>
#include <vector>

#include "dem/color.h"
#include "dem/projection.h"

namespace chromalift {

struct Candidate {
    std::vector<std::size_t> support;
    std::vector<std::size_t> observables;
    double css_score;
    std::size_t color;
    std::int64_t lift_weight;
};

struct ColorAttempt {
    bool restriction_feasible = false;
    std::vector<std::size_t> restriction_edges;
    std::optional<Candidate> candidate;
};

bool better_candidate(const Candidate& first, const Candidate& second);

// The immutable sector and color decompositions must outlive this workspace.
class SectorDecoder final {
public:
    SectorDecoder(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors);
    ~SectorDecoder();

    SectorDecoder(const SectorDecoder&) = delete;
    SectorDecoder& operator=(const SectorDecoder&) = delete;

    ColorAttempt generate(std::size_t color, std::span<const std::uint8_t> syndrome);
    std::optional<Candidate> lift(std::size_t color, std::span<const std::uint8_t> syndrome,
                                  std::span<const std::size_t> restriction_edges);

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace chromalift
