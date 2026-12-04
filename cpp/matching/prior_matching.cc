// SPDX-License-Identifier: Apache-2.0

#include "matching/prior_matching.h"

#include <algorithm>
#include <iterator>
#include <stdexcept>
#include <utility>

namespace chromalift {

PriorMatcher::PriorMatcher(std::shared_ptr<const GraphTopology> topology,
                           std::span<const ParityPrior> priors) {
    if (!topology) {
        throw std::invalid_argument("Prior matching requires a graph topology");
    }
    const auto& edges = topology->edges();
    if (priors.size() != edges.size()) {
        throw std::invalid_argument("Prior matching requires one prior per graph edge");
    }

    num_nodes_ = topology->num_nodes();
    std::vector<bool> offset(num_nodes_, false);
    std::vector<MatchingEdge> active_edges;
    active_edges.reserve(edges.size());
    base_weights_.reserve(edges.size());
    active_edge_ids_.reserve(edges.size());
    for (std::size_t edge = 0; edge < edges.size(); ++edge) {
        const auto& prior = priors[edge];
        if (prior.minority != 0.0) {
            active_edge_ids_.push_back(edge);
            active_edges.push_back(edges[edge]);
            base_weights_.push_back(prior.log_odds());
        } else if (prior.inverted) {
            forced_edge_ids_.push_back(edge);
            const auto [first, second] = edges[edge];
            for (auto node : {first, second}) {
                if (node != kBoundary) {
                    offset[node] = !offset[node];
                }
            }
        }
    }
    for (std::size_t node = 0; node < num_nodes_; ++node) {
        if (offset[node]) {
            forced_syndrome_.push_back(node);
        }
    }

    auto residual_topology = std::make_shared<const GraphTopology>(num_nodes_, std::move(active_edges));
    matcher_ = std::make_unique<MatchingEngine>(std::move(residual_topology), base_weights_);
}

MatchingResult PriorMatcher::solve(std::span<const std::size_t> odd_nodes) {
    sorted_nodes_.assign(odd_nodes.begin(), odd_nodes.end());
    std::sort(sorted_nodes_.begin(), sorted_nodes_.end());
    if (!sorted_nodes_.empty() && sorted_nodes_.back() >= num_nodes_) {
        throw std::invalid_argument("Prior matching detection node out of range");
    }
    if (std::adjacent_find(sorted_nodes_.begin(), sorted_nodes_.end()) != sorted_nodes_.end()) {
        throw std::invalid_argument("Prior matching detection nodes must be unique");
    }

    residual_nodes_.clear();
    std::set_symmetric_difference(sorted_nodes_.begin(), sorted_nodes_.end(),
                                  forced_syndrome_.begin(), forced_syndrome_.end(),
                                  std::back_inserter(residual_nodes_));
    auto result = matcher_->solve(residual_nodes_);
    if (!result.feasible) {
        return result;
    }

    for (auto& edge : result.edge_ids) {
        edge = active_edge_ids_[edge];
    }
    result.edge_ids.insert(result.edge_ids.end(), forced_edge_ids_.begin(), forced_edge_ids_.end());
    std::sort(result.edge_ids.begin(), result.edge_ids.end());
    return result;
}

void PriorMatcher::set_active_weights(std::span<const double> weights) {
    matcher_->set_weights(weights);
    using_base_weights_ = false;
}

void PriorMatcher::restore_base_weights() {
    if (!using_base_weights_) {
        matcher_->set_weights(base_weights_);
        using_base_weights_ = true;
    }
}

double PriorMatcher::weight_scale() const {
    return matcher_->weight_scale();
}

std::size_t PriorMatcher::workspace_builds() const {
    return matcher_->workspace_builds();
}

}  // namespace chromalift
