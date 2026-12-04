// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <span>
#include <utility>
#include <vector>

#include "dem/color.h"
#include "dem/projection.h"
#include "search/perturbation.h"

namespace chromalift {

struct Candidate {
    std::vector<std::size_t> support;
    std::vector<std::size_t> observables;
    double css_score;
    std::size_t color;
    std::int64_t lift_weight;
    std::size_t member = 0;
    std::size_t relift_depth = 0;
    bool rescored = false;
};

struct ColorAttempt {
    bool restriction_feasible = false;
    std::vector<std::size_t> restriction_edges;
    std::optional<Candidate> candidate;
    std::size_t color = 0;
    std::size_t member = 0;
    bool lift_called = false;
    std::int64_t restriction_weight = 0;
};

bool better_candidate(const Candidate& first, const Candidate& second);

// Inputs are full-color Stage 2 weights in common log-odds units, in RGB order.
std::optional<std::size_t> select_lee_shared_color(const std::array<std::optional<double>, 3>& weights);

// The immutable sector and color decompositions must outlive this workspace.
class SectorDecoder final {
public:
    SectorDecoder(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors,
                  PerturbationConfig perturbation = {},
                  std::span<const ParityPrior> conditional_priors = {});
    ~SectorDecoder();

    SectorDecoder(const SectorDecoder&) = delete;
    SectorDecoder& operator=(const SectorDecoder&) = delete;

    ColorAttempt generate(std::size_t color, std::span<const std::uint8_t> syndrome);
    std::vector<ColorAttempt> generate_ensemble(std::size_t color,
                                               std::span<const std::uint8_t> syndrome,
                                               std::uint64_t shot_id);
    std::optional<Candidate> lift(std::size_t color, std::span<const std::uint8_t> syndrome,
                                  std::span<const std::size_t> restriction_edges);
    std::optional<Candidate> rescore(const Candidate& seed, std::span<const std::uint8_t> syndrome);
    std::pair<std::size_t, std::size_t> workspace_builds() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace chromalift
