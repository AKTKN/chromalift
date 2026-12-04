// SPDX-License-Identifier: Apache-2.0
// Portions adapted from PyMatching, Copyright 2022 PyMatching Contributors.

#include "matching.h"

#include <algorithm>
#include <cmath>
#include <iterator>
#include <map>
#include <stdexcept>
#include <utility>

#include "pymatching/sparse_blossom/matcher/mwpm.h"

namespace chromalift {
namespace {

// PyMatching v2.4.0, user_graph.h and UserGraph::get_edge_weight_normalising_constant.
constexpr std::int32_t kMaxWeight = (1 << 24) - 1;

struct EdgeGroup {
    MatchingEdge endpoints;
    std::vector<std::size_t> source_ids;
    std::size_t first_slot = 0;
    std::size_t second_slot = 0;
};

struct WeightState {
    double scale = 1.0;
    std::vector<double> original;
    std::vector<std::int32_t> quantized;
    std::vector<std::size_t> negative_ids;
    std::vector<std::size_t> syndrome_offset;
    std::vector<std::size_t> representatives;
};

void sort_xor(std::vector<std::size_t>& indices) {
    std::sort(indices.begin(), indices.end());
    std::size_t kept = 0;
    for (std::size_t first = 0; first < indices.size();) {
        std::size_t end = first + 1;
        while (end < indices.size() && indices[end] == indices[first]) {
            ++end;
        }
        if ((end - first) % 2 != 0) {
            indices[kept++] = indices[first];
        }
        first = end;
    }
    indices.resize(kept);
}

double quantization_scale(std::span<const double> weights) {
    double max_abs_weight = 0.0;
    bool all_integral = true;
    for (double weight : weights) {
        if (!std::isfinite(weight) || std::abs(weight) > kMaxWeight) {
            throw std::invalid_argument(
                "Matching weights must be finite and have magnitude at most 16777215");
        }
        max_abs_weight = std::max(max_abs_weight, std::abs(weight));
        all_integral = all_integral && std::round(weight) == weight;
    }
    const double scale = all_integral ? 1.0 : kMaxWeight / max_abs_weight;
    if (!std::isfinite(scale)) {
        throw std::invalid_argument("Matching weights require a nonfinite quantization scale");
    }
    return scale;
}

}  // namespace

GraphTopology::GraphTopology(std::size_t num_nodes, std::vector<MatchingEdge> edges)
    : num_nodes_(num_nodes), edges_(std::move(edges)) {
    const auto valid_endpoint = [num_nodes](std::size_t node) {
        return node < num_nodes || node == kBoundary;
    };
    for (const auto& edge : edges_) {
        if (!valid_endpoint(edge.first) || !valid_endpoint(edge.second)) {
            throw std::invalid_argument("Matching edge endpoint out of range");
        }
        if (edge.first == edge.second && edge.first != kBoundary) {
            throw std::invalid_argument("Matching edge repeats a real endpoint");
        }
    }
}

struct MatchingEngine::Impl {
    explicit Impl(std::shared_ptr<const GraphTopology> topology, std::span<const double> weights)
        : topology_(std::move(topology)) {
        if (!topology_) {
            throw std::invalid_argument("Matching topology is required");
        }
        compile_groups();
        compile_components();
        set_weights(weights);
        rebuild_workspace();
    }

    void compile_groups() {
        const auto& edges = topology_->edges();
        std::map<std::pair<std::size_t, std::size_t>, std::size_t> group_indices;
        for (std::size_t index = 0; index < edges.size(); ++index) {
            const auto [first, second] = std::minmax(edges[index].first, edges[index].second);
            if (first == kBoundary) {
                continue;
            }
            const auto [entry, inserted] = group_indices.try_emplace({first, second}, groups_.size());
            if (inserted) {
                groups_.push_back({{first, second}, {}});
            }
            groups_[entry->second].source_ids.push_back(index);
        }
        // The vendor stores the single boundary neighbor, when present, at slot zero.
        std::stable_partition(groups_.begin(), groups_.end(), [](const EdgeGroup& group) {
            return group.endpoints.second == kBoundary;
        });
        groups_by_slot_.resize(topology_->num_nodes());
        for (std::size_t index = 0; index < groups_.size(); ++index) {
            auto& group = groups_[index];
            const auto [first, second] = group.endpoints;
            group.first_slot = groups_by_slot_[first].size();
            groups_by_slot_[first].push_back(index);
            if (second != kBoundary) {
                group.second_slot = groups_by_slot_[second].size();
                groups_by_slot_[second].push_back(index);
            }
        }
    }

    void compile_components() {
        component_by_node_.assign(topology_->num_nodes(), kBoundary);
        std::vector<std::size_t> pending;
        for (std::size_t root = 0; root < component_by_node_.size(); ++root) {
            if (component_by_node_[root] != kBoundary) {
                continue;
            }
            const std::size_t component = component_has_boundary_.size();
            component_has_boundary_.push_back(false);
            component_by_node_[root] = component;
            pending.push_back(root);
            while (!pending.empty()) {
                const std::size_t node = pending.back();
                pending.pop_back();
                for (const auto index : groups_by_slot_[node]) {
                    const auto [first, second] = groups_[index].endpoints;
                    const std::size_t neighbor = first == node ? second : first;
                    if (neighbor == kBoundary) {
                        component_has_boundary_[component] = true;
                    } else if (component_by_node_[neighbor] == kBoundary) {
                        component_by_node_[neighbor] = component;
                        pending.push_back(neighbor);
                    }
                }
            }
        }
    }

    void rebuild_workspace() {
        pm::MatchingGraph matching_graph(topology_->num_nodes(), 0);
        pm::SearchGraph search_graph(topology_->num_nodes());
        // Every compiled adjacency slot is inserted once, including the boundary slot.
        for (std::size_t node = 0; node < groups_by_slot_.size(); ++node) {
            const auto degree = groups_by_slot_[node].size();
            auto& matching = matching_graph.nodes[node];
            matching.neighbors.reserve(degree);
            matching.neighbor_weights.reserve(degree);
            matching.neighbor_observables.reserve(degree);
            matching.neighbor_implied_weights.reserve(degree);
            auto& search = search_graph.nodes[node];
            search.neighbors.reserve(degree);
            search.neighbor_weights.reserve(degree);
            search.neighbor_observable_indices.reserve(degree);
            search.neighbor_markers.reserve(degree);
            search.neighbor_implied_weights.reserve(degree);
        }
        for (const auto& group : groups_) {
            const auto [first, second] = group.endpoints;
            if (second == kBoundary) {
                matching_graph.add_boundary_edge(first, 0, {});
                search_graph.add_boundary_edge(first, 0, {});
            } else {
                matching_graph.add_edge(first, second, 0, {});
                search_graph.add_edge(first, second, 0, {});
            }
        }
        // ChromaLift inserts empty implied-weight rules. Drop their staging map before
        // the vendor move constructor copies it.
        matching_graph.edges_to_implied_weights_unconverted.clear();
        workspace_ = std::make_unique<pm::Mwpm>(
            pm::GraphFlooder(std::move(matching_graph)), pm::SearchFlooder(std::move(search_graph)));
        apply_weights();
        ++workspace_builds_;
    }

    void set_weights(std::span<const double> weights) {
        const auto& edges = topology_->edges();
        if (weights.size() != edges.size()) {
            throw std::invalid_argument("Matching needs one weight per edge");
        }
        WeightState next;
        next.scale = quantization_scale(weights);
        next.original.assign(weights.begin(), weights.end());
        next.quantized.reserve(weights.size());
        for (std::size_t index = 0; index < weights.size(); ++index) {
            const auto quantized = static_cast<std::int32_t>(std::round(weights[index] * next.scale));
            next.quantized.push_back(quantized);
            if (quantized < 0) {
                next.negative_ids.push_back(index);
                const auto [first, second] = edges[index];
                if (first != kBoundary) {
                    next.syndrome_offset.push_back(first);
                }
                if (second != kBoundary) {
                    next.syndrome_offset.push_back(second);
                }
            }
        }
        sort_xor(next.syndrome_offset);

        // The signed offset includes every negative source variable. After that
        // substitution, the cheapest toggle in a parallel group represents its parity.
        next.representatives.reserve(groups_.size());
        for (const auto& group : groups_) {
            const auto best = std::min_element(
                group.source_ids.begin(), group.source_ids.end(), [&](std::size_t first, std::size_t second) {
                    return std::abs(next.quantized[first]) < std::abs(next.quantized[second]);
                });
            next.representatives.push_back(*best);
        }
        weights_ = std::move(next);
        if (workspace_) {
            apply_weights();
        }
    }

    void apply_weights() {
        auto& matching_nodes = workspace_->flooder.graph.nodes;
        auto& search_nodes = workspace_->search_flooder.graph.nodes;
        for (std::size_t index = 0; index < groups_.size(); ++index) {
            const auto& group = groups_[index];
            const auto [first, second] = group.endpoints;
            // Doubling yields integer collision times even when two regions grow toward each other.
            const auto weight = weights_.quantized[weights_.representatives[index]];
            const auto ticks = static_cast<pm::weight_int>(2 * std::abs(weight));
            matching_nodes[first].neighbor_weights[group.first_slot] = ticks;
            search_nodes[first].neighbor_weights[group.first_slot] = ticks;
            if (second != kBoundary) {
                matching_nodes[second].neighbor_weights[group.second_slot] = ticks;
                search_nodes[second].neighbor_weights[group.second_slot] = ticks;
            }
        }
    }

    bool feasible_syndrome() {
        component_parity_.clear();
        for (const auto node : sorted_nodes_) {
            const auto component = component_by_node_[node];
            if (!component_has_boundary_[component]) {
                component_parity_.push_back(component);
            }
        }
        sort_xor(component_parity_);
        return component_parity_.empty();
    }

    void append_match_paths() {
        // Adapt the event processing and edge extraction sequence from
        // PyMatching v2.4.0, sparse_blossom/driver/mwpm_decoding.cc.
        auto& mwpm = *workspace_;
        auto& flooder = mwpm.flooder;
        if (!flooder.queue.empty()) {
            throw std::runtime_error("Matching workspace contains pending events before solve");
        }
        flooder.queue.cur_time = 0;
        flooder.match_edges.clear();
        auto& nodes = flooder.graph.nodes;
        for (const auto index : shifted_nodes_) {
            mwpm.create_detection_event(&nodes[index]);
        }
        auto event = flooder.run_until_next_mwpm_notification();
        while (event.event_type != pm::NO_EVENT) {
            mwpm.process_event(event);
            event = flooder.run_until_next_mwpm_notification();
        }
        if (mwpm.node_arena.allocated.size() != mwpm.node_arena.available.size()) {
            throw std::runtime_error("Sparse Blossom left unmatched nodes for a feasible syndrome");
        }
        for (const auto index : shifted_nodes_) {
            if (nodes[index].region_that_arrived) {
                mwpm.shatter_blossom_and_extract_match_edges(
                    nodes[index].region_that_arrived_top, flooder.match_edges);
            }
        }
        if (flooder.region_arena.allocated.size() != flooder.region_arena.available.size()) {
            throw std::runtime_error("Sparse Blossom left live regions after extracting matches");
        }
        auto& search = mwpm.search_flooder;
        for (const auto& edge : flooder.match_edges) {
            const auto from = static_cast<std::size_t>(edge.loc_from - nodes.data());
            const auto to = edge.loc_to ? static_cast<std::size_t>(edge.loc_to - nodes.data()) : kBoundary;
            search.iter_edges_on_shortest_path_from_middle(
                from, to, [&](const pm::SearchGraphEdge& path_edge) {
                    const auto node = static_cast<std::size_t>(
                        path_edge.detector_node - search.graph.nodes.data());
                    const auto group = groups_by_slot_[node][path_edge.neighbor_index];
                    toggled_ids_.push_back(weights_.representatives[group]);
                });
        }
        flooder.match_edges.clear();
    }

    MatchingResult solve(std::span<const std::size_t> odd_nodes) {
        sorted_nodes_.assign(odd_nodes.begin(), odd_nodes.end());
        std::sort(sorted_nodes_.begin(), sorted_nodes_.end());
        if (!sorted_nodes_.empty() && sorted_nodes_.back() >= topology_->num_nodes()) {
            throw std::invalid_argument("Matching detection node out of range");
        }
        if (std::adjacent_find(sorted_nodes_.begin(), sorted_nodes_.end()) != sorted_nodes_.end()) {
            throw std::invalid_argument("Matching detection nodes must be unique");
        }
        if (!feasible_syndrome()) {
            return {false, {}, 0, 0.0};
        }

        shifted_nodes_.clear();
        std::set_symmetric_difference(
            sorted_nodes_.begin(), sorted_nodes_.end(),
            weights_.syndrome_offset.begin(), weights_.syndrome_offset.end(),
            std::back_inserter(shifted_nodes_));
        toggled_ids_.assign(weights_.negative_ids.begin(), weights_.negative_ids.end());
        if (!shifted_nodes_.empty()) {
            if (!workspace_) {
                rebuild_workspace();
            }
            try {
                append_match_paths();
            } catch (...) {
                // Discard a potentially half-mutated native workspace. The next solve
                // can rebuild it from the intact topology and committed weights.
                workspace_.reset();
                throw;
            }
        }
        sort_xor(toggled_ids_);
        MatchingResult result{true, toggled_ids_, 0, 0.0};
        for (const auto index : result.edge_ids) {
            const std::int64_t quantized = weights_.quantized[index];
            const std::int64_t current = result.quantized_weight;
            if (quantized >= 0 ? current > std::numeric_limits<std::int64_t>::max() - quantized
                               : current < std::numeric_limits<std::int64_t>::min() - quantized) {
                throw std::overflow_error("Matching correction weight exceeds int64 range");
            }
            result.quantized_weight += quantized;
            result.weight += weights_.original[index];
        }
        return result;
    }

    std::shared_ptr<const GraphTopology> topology_;
    std::vector<EdgeGroup> groups_;
    std::vector<std::vector<std::size_t>> groups_by_slot_;
    std::vector<std::size_t> component_by_node_;
    std::vector<bool> component_has_boundary_;
    WeightState weights_;
    std::unique_ptr<pm::Mwpm> workspace_;
    std::size_t workspace_builds_ = 0;
    std::vector<std::size_t> sorted_nodes_;
    std::vector<std::size_t> component_parity_;
    std::vector<std::size_t> shifted_nodes_;
    std::vector<std::size_t> toggled_ids_;
};

MatchingEngine::MatchingEngine(std::shared_ptr<const GraphTopology> topology, std::span<const double> weights)
    : impl_(std::make_unique<Impl>(std::move(topology), weights)) {}

MatchingEngine::~MatchingEngine() = default;

void MatchingEngine::set_weights(std::span<const double> weights) {
    impl_->set_weights(weights);
}

MatchingResult MatchingEngine::solve(std::span<const std::size_t> odd_nodes) {
    return impl_->solve(odd_nodes);
}

double MatchingEngine::weight_scale() const {
    return impl_->weights_.scale;
}

std::size_t MatchingEngine::workspace_builds() const {
    return impl_->workspace_builds_;
}

}  // namespace chromalift
