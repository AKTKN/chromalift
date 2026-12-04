// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <memory>
#include <span>
#include <vector>

namespace chromalift {

inline constexpr std::size_t kBoundary = std::numeric_limits<std::size_t>::max();

// A boundary endpoint has no parity constraint. Two boundary endpoints encode
// a zero-support variable. The edge ID is its position in the input vector.
struct MatchingEdge {
    std::size_t first;
    std::size_t second;
};

class GraphTopology final {
public:
    GraphTopology(std::size_t num_nodes, std::vector<MatchingEdge> edges);

    std::size_t num_nodes() const { return num_nodes_; }
    const std::vector<MatchingEdge>& edges() const { return edges_; }

private:
    const std::size_t num_nodes_;
    const std::vector<MatchingEdge> edges_;
};

struct MatchingResult {
    bool feasible;
    std::vector<std::size_t> edge_ids;
    std::int64_t quantized_weight;
    double weight;
};

// One mutable solver workspace per engine. The shared topology is immutable.
class MatchingEngine final {
public:
    MatchingEngine(std::shared_ptr<const GraphTopology> topology, std::span<const double> weights);
    ~MatchingEngine();

    MatchingEngine(const MatchingEngine&) = delete;
    MatchingEngine& operator=(const MatchingEngine&) = delete;

    void set_weights(std::span<const double> weights);
    MatchingResult solve(std::span<const std::size_t> odd_nodes);
    double weight_scale() const;
    std::size_t workspace_builds() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace chromalift
