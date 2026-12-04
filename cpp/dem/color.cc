// SPDX-License-Identifier: Apache-2.0

#include "dem/color.h"

#include <algorithm>
#include <map>
#include <stdexcept>
#include <string>
#include <utility>

namespace chromalift {
namespace {

MatchingEdge edge_from_rows(const std::vector<std::size_t>& rows) {
    return {rows.empty() ? kBoundary : rows.front(), rows.size() == 2 ? rows.back() : kBoundary};
}

void verify_incidence(const SectorProjection& sector, const ColorDecomposition& decomposition) {
    const auto& restriction_edges = decomposition.stage1_topology->edges();
    const auto& lift_edges = decomposition.stage2_topology->edges();
    const auto physical_lift_rows = decomposition.lift_detector_ids.size();
    std::vector<std::size_t> recovered;
    for (std::size_t source = 0; source < sector.variables.size(); ++source) {
        const auto restriction = decomposition.source_to_stage1[source];
        const auto lift = decomposition.source_to_stage2[source];
        if (lift == kNoIndex) {
            if (restriction != kNoIndex) {
                throw std::logic_error("Excluded CSS source has a restriction edge");
            }
            continue;
        }
        if (decomposition.stage2_to_source[lift] != source) {
            throw std::logic_error("Stage 2 edge does not map back to its CSS source");
        }

        recovered.clear();
        if (restriction != kNoIndex) {
            const auto [first, second] = restriction_edges[restriction];
            for (auto row : {first, second}) {
                if (row != kBoundary) {
                    recovered.push_back(decomposition.restriction_detector_ids[row]);
                }
            }
            const auto& sources = decomposition.stage1_sources[restriction];
            if (!std::binary_search(sources.begin(), sources.end(), source)) {
                throw std::logic_error("Stage 1 edge is missing its contributing CSS source");
            }
        }

        std::size_t virtual_edge = kNoIndex;
        const auto [first, second] = lift_edges[lift];
        for (auto row : {first, second}) {
            if (row == kBoundary) {
                continue;
            }
            if (row < physical_lift_rows) {
                recovered.push_back(decomposition.lift_detector_ids[row]);
            } else {
                if (virtual_edge != kNoIndex) {
                    throw std::logic_error("Stage 2 edge has more than one virtual row");
                }
                virtual_edge = row - physical_lift_rows;
            }
        }
        std::sort(recovered.begin(), recovered.end());
        if (virtual_edge != restriction || recovered != sector.variables[source].detectors) {
            throw std::logic_error("Stage graph incidence does not reproduce the CSS source");
        }
    }
}

ColorDecomposition decompose_color(const GlobalDem& dem, const SectorProjection& sector,
                                   std::size_t color, SupportPolicy policy) {
    ColorDecomposition result{};
    result.color = color;

    std::vector<std::size_t> restriction_rows(sector.detector_ids.size(), kNoIndex);
    std::vector<std::size_t> lift_rows(sector.detector_ids.size(), kNoIndex);
    for (std::size_t detector = 0; detector < sector.detector_ids.size(); ++detector) {
        const auto& metadata = dem.detectors.at(sector.detector_ids[detector]);
        const bool selected = metadata.color == color;
        auto& ids = selected ? result.lift_detector_ids : result.restriction_detector_ids;
        auto& rows = selected ? lift_rows : restriction_rows;
        rows[detector] = ids.size();
        ids.push_back(detector);
    }

    result.source_to_stage1.assign(sector.variables.size(), kNoIndex);
    result.source_to_stage2.assign(sector.variables.size(), kNoIndex);
    std::vector<MatchingEdge> restriction_edges;
    std::vector<MatchingEdge> lift_edges;
    std::map<std::pair<std::size_t, std::size_t>, std::size_t> restriction_by_endpoints;
    std::vector<std::size_t> restricted;
    std::vector<std::size_t> lifted;
    for (std::size_t source = 0; source < sector.variables.size(); ++source) {
        const auto& variable = sector.variables[source];
        restricted.clear();
        lifted.clear();
        for (const auto detector : variable.detectors) {
            const auto restriction = restriction_rows.at(detector);
            if (restriction != kNoIndex) {
                restricted.push_back(restriction);
            } else {
                lifted.push_back(lift_rows[detector]);
            }
        }
        const auto lift_degree = lifted.size() + !restricted.empty();
        if (restricted.size() > 2 || lift_degree > 2) {
            if (policy == SupportPolicy::Strict) {
                constexpr std::array colors{"red", "green", "blue"};
                const std::string basis = sector.basis == Basis::X ? "X" : "Z";
                throw std::invalid_argument(
                    "Non-graphlike CSS source " + std::to_string(source) + " in " + basis +
                    " sector, " + colors[color] + " color, with " +
                    std::to_string(restricted.size()) + " Stage 1 and " + std::to_string(lift_degree) +
                    " Stage 2 endpoints");
            }
            continue;
        }

        if (!restricted.empty()) {
            const auto edge = edge_from_rows(restricted);
            const auto [entry, inserted] = restriction_by_endpoints.try_emplace(
                std::pair{edge.first, edge.second}, restriction_edges.size());
            const auto restriction = entry->second;
            if (inserted) {
                restriction_edges.push_back(edge);
                result.stage1_sources.emplace_back();
                result.stage1_priors.emplace_back();
            }
            result.source_to_stage1[source] = restriction;
            result.stage1_sources[restriction].push_back(source);
            result.stage1_priors[restriction].add(variable.prior);
            lifted.push_back(result.lift_detector_ids.size() + restriction);
        }

        result.source_to_stage2[source] = lift_edges.size();
        result.stage2_to_source.push_back(source);
        lift_edges.push_back(edge_from_rows(lifted));
    }

    const auto lift_width = result.lift_detector_ids.size() + restriction_edges.size();
    result.stage1_topology = std::make_shared<const GraphTopology>(
        result.restriction_detector_ids.size(), std::move(restriction_edges));
    result.stage2_topology = std::make_shared<const GraphTopology>(lift_width, std::move(lift_edges));
    verify_incidence(sector, result);
    return result;
}

}  // namespace

std::array<ColorDecomposition, 3> build_color_decompositions(
    const GlobalDem& dem, const SectorProjection& sector, SupportPolicy policy) {
    return {decompose_color(dem, sector, 0, policy), decompose_color(dem, sector, 1, policy),
            decompose_color(dem, sector, 2, policy)};
}

}  // namespace chromalift
