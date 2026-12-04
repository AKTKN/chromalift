// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstddef>
#include <memory>
#include <vector>

#include "dem/projection.h"
#include "matching/matching.h"

namespace chromalift {

enum class SupportPolicy { Strict, LeeCompatible };

struct ColorDecomposition {
    std::size_t color;
    // Compact physical row IDs map back to the sector's detector order.
    std::vector<std::size_t> restriction_detector_ids;
    std::vector<std::size_t> lift_detector_ids;
    std::shared_ptr<const GraphTopology> stage1_topology;
    std::shared_ptr<const GraphTopology> stage2_topology;
    std::vector<std::vector<std::size_t>> stage1_sources;
    std::vector<ParityPrior> stage1_priors;
    // kNoIndex means the source has no restriction edge or was excluded.
    std::vector<std::size_t> source_to_stage1;
    // kNoIndex means the source was excluded.
    std::vector<std::size_t> source_to_stage2;
    std::vector<std::size_t> stage2_to_source;
};

std::array<ColorDecomposition, 3> build_color_decompositions(
    const GlobalDem& dem, const SectorProjection& sector, SupportPolicy policy);

}  // namespace chromalift
