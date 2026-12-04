// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <memory>
#include <span>
#include <vector>

#include "dem/projection.h"
#include "matching/matching.h"

namespace chromalift {

// Match stochastic variables after applying the parity of the forced edges.
class PriorMatcher final {
public:
    PriorMatcher(std::shared_ptr<const GraphTopology> topology, std::span<const ParityPrior> priors);
    MatchingResult solve(std::span<const std::size_t> odd_nodes);
    void set_active_weights(std::span<const double> weights);
    void restore_base_weights();
    double weight_scale() const;
    std::size_t workspace_builds() const;

private:
    std::size_t num_nodes_ = 0;
    std::vector<std::size_t> active_edge_ids_;
    std::vector<std::size_t> forced_edge_ids_;
    std::vector<std::size_t> forced_syndrome_;
    std::vector<std::size_t> sorted_nodes_;
    std::vector<std::size_t> residual_nodes_;
    std::vector<double> base_weights_;
    bool using_base_weights_ = true;
    std::unique_ptr<MatchingEngine> matcher_;
};

}  // namespace chromalift
