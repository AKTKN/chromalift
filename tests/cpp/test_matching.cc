#include "matching/matching.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {
using chromalift::GraphTopology;
using chromalift::MatchingEdge;
using chromalift::MatchingEngine;
using chromalift::MatchingResult;
using chromalift::kBoundary;

constexpr double max_tick = (1 << 24) - 1;
using Support = std::vector<std::size_t>;

struct Minimum {
    std::int64_t score;
    std::vector<Support> minimizers;
};

struct Fixture {
    std::string name;
    std::size_t num_nodes;
    std::vector<MatchingEdge> edges;
    std::vector<double> base;
    std::vector<double> alternate;
};

void require(bool condition, const std::string& context) {
    if (!condition) {
        throw std::runtime_error(context);
    }
}

template <typename Operation>
void expect_invalid(Operation operation, const std::string& context) {
    try {
        operation();
    } catch (const std::logic_error&) {
        return;
    }
    throw std::runtime_error("accepted invalid " + context);
}

double expected_scale(const std::vector<double>& weights) {
    double maximum = 0;
    bool fractional = false;
    for (const auto weight : weights) {
        maximum = std::max(maximum, std::abs(weight));
        fractional = fractional || weight != std::trunc(weight);
    }
    return fractional ? max_tick / maximum : 1;
}

std::size_t incidence_bit(std::size_t vertex) {
    return vertex == kBoundary ? 0 : std::size_t{1} << vertex;
}

std::vector<std::optional<Minimum>> enumerate_subsets(
    const Fixture& fixture, const std::vector<double>& weights) {
    // Score every assignment directly to the original labeled edges. This
    // oracle uses neither matching paths nor a signed/parallel reduction.
    const auto scale = expected_scale(weights);
    std::vector<std::optional<Minimum>> minima(std::size_t{1} << fixture.num_nodes);
    const auto subset_count = std::size_t{1} << fixture.edges.size();
    for (std::size_t bits = 0; bits < subset_count; ++bits) {
        std::size_t parity = 0;
        std::int64_t score = 0;
        Support support;
        for (std::size_t id = 0; id < fixture.edges.size(); ++id) {
            if ((bits >> id) & 1) {
                const auto& edge = fixture.edges[id];
                parity ^= incidence_bit(edge.first) ^ incidence_bit(edge.second);
                score += std::llround(weights[id] * scale);
                support.push_back(id);
            }
        }
        auto& best = minima[parity];
        if (!best || score < best->score) {
            best = Minimum{score, {}};
        }
        if (score == best->score) {
            best->minimizers.push_back(std::move(support));
        }
    }
    return minima;
}

Support odd_nodes(std::size_t num_nodes, std::size_t parity) {
    Support nodes;
    for (std::size_t node = 0; node < num_nodes; ++node) {
        if ((parity >> node) & 1) {
            nodes.push_back(node);
        }
    }
    return nodes;
}

void check_optimum(const MatchingResult& actual, const std::optional<Minimum>& expected,
                   const std::vector<double>& weights, const std::string& context) {
    require(actual.feasible == expected.has_value(), "feasibility: " + context);
    if (!expected) {
        require(actual.edge_ids.empty() && actual.quantized_weight == 0 && actual.weight == 0,
                "infeasible solution retained state: " + context);
        return;
    }
    require(actual.quantized_weight == expected->score, "quantized optimum: " + context);
    require(std::find(expected->minimizers.begin(), expected->minimizers.end(), actual.edge_ids)
                != expected->minimizers.end(),
            "labeled support did not reach the syndrome and optimum: " + context);
    double reconstructed_cost = 0;
    for (const auto id : actual.edge_ids) {
        reconstructed_cost += weights[id];
    }
    require(actual.weight == reconstructed_cost, "original-domain cost: " + context);
}

bool same_result(const MatchingResult& left, const MatchingResult& right) {
    return left.feasible == right.feasible && left.edge_ids == right.edge_ids
        && left.quantized_weight == right.quantized_weight && left.weight == right.weight;
}

void check_workspace(const Fixture& fixture, const std::vector<double>& weights,
                     MatchingEngine& reused, MatchingEngine& fresh) {
    const auto expected = enumerate_subsets(fixture, weights);
    require(reused.weight_scale() == expected_scale(weights), "weight scale: " + fixture.name);
    require(fresh.weight_scale() == reused.weight_scale(), "fresh weight scale: " + fixture.name);

    for (std::size_t parity = expected.size(); parity-- > 0;) {
        auto nodes = odd_nodes(fixture.num_nodes, parity);
        const auto first = reused.solve(nodes);
        const auto context = fixture.name + ", syndrome " + std::to_string(parity);
        check_optimum(first, expected[parity], weights, context);
        require(same_result(first, fresh.solve(nodes)), "fresh solve differs: " + context);
        std::reverse(nodes.begin(), nodes.end());
        reused.solve(Support{});
        require(same_result(first, reused.solve(nodes)), "repeat/order differs: " + context);
    }
}

void check_fixture(const Fixture& fixture) {
    const auto topology = std::make_shared<const GraphTopology>(fixture.num_nodes, fixture.edges);
    require(topology->num_nodes() == fixture.num_nodes, "node count: " + fixture.name);
    require(topology->edges().size() == fixture.edges.size(), "edge count: " + fixture.name);
    MatchingEngine workspace(topology, fixture.base);
    MatchingEngine base(topology, fixture.base);
    check_workspace(fixture, fixture.base, workspace, base);

    workspace.set_weights(fixture.alternate);
    MatchingEngine alternate(topology, fixture.alternate);
    check_workspace(fixture, fixture.alternate, workspace, alternate);
    check_workspace(fixture, fixture.base, base, base);

    workspace.set_weights(fixture.base);
    check_workspace(fixture, fixture.base, workspace, base);
}

void check_parallel_ties() {
    const auto topology = std::make_shared<const GraphTopology>(
        2, std::vector<MatchingEdge>{{0, 1}, {1, 0}, {kBoundary, kBoundary}});
    const Support odd{0, 1};
    MatchingEngine engine(topology, std::vector<double>{2, 2, 0});
    require(engine.solve(odd).edge_ids == Support{0}, "equal parallel costs prefer first edge");
    engine.set_weights(std::vector<double>{9, 2, 0});
    require(engine.solve(odd).edge_ids == Support{1}, "reweight switches parallel representative");
    engine.set_weights(std::vector<double>{1.00000003, 1, max_tick});
    const auto tied_ticks = engine.solve(odd);
    require(tied_ticks.edge_ids == Support{0} && tied_ticks.quantized_weight == 1
                && tied_ticks.weight == 1.00000003,
            "quantized parallel tie and raw cost were not distinguished");

    // At zero syndrome undo the first negative edge to break a transformed
    // tie. The remaining raw positive/negative decision follows XOR parity.
    engine.set_weights(std::vector<double>{-2, 2, -1});
    const auto cancellation = engine.solve(Support{});
    require(cancellation.edge_ids == Support{2} && cancellation.quantized_weight == -1,
            "signed parallel tie was not resolved in the transformed graph");
}

void check_invalid_input_and_recovery() {
    expect_invalid([] { GraphTopology(2, {{0, 0}}); }, "self-loop");
    expect_invalid([] { GraphTopology(2, {{0, 2}}); }, "edge endpoint");
    expect_invalid([] { GraphTopology(0, {{0, kBoundary}}); }, "edge out of empty graph");
    const auto topology = std::make_shared<const GraphTopology>(
        2, std::vector<MatchingEdge>{{0, 1}, {kBoundary, kBoundary}});
    expect_invalid([&] { MatchingEngine(topology, std::vector<double>{1}); }, "initial weights");
    const std::vector<double> weights{0.5, -2.0};
    MatchingEngine engine(topology, weights);
    const Support odd{0, 1};
    const auto expected = engine.solve(odd);
    const auto scale = engine.weight_scale();

    for (double invalid : {
             std::numeric_limits<double>::quiet_NaN(), std::numeric_limits<double>::infinity(),
             -std::numeric_limits<double>::infinity(), max_tick + 1, -max_tick - 1}) {
        expect_invalid([&] { engine.set_weights(std::vector<double>{8, invalid}); }, "weight");
        require(engine.weight_scale() == scale && same_result(engine.solve(odd), expected),
                "failed weight update changed a live context");
    }
    const auto tiny = std::numeric_limits<double>::denorm_min();
    expect_invalid([&] { engine.set_weights(std::vector<double>{tiny, -tiny}); }, "weight scale");
    expect_invalid([&] { engine.set_weights(std::vector<double>{0}); }, "weight count");
    expect_invalid([&] { engine.solve(Support{0, 0}); }, "repeated odd node");
    expect_invalid([&] { engine.solve(Support{0, 2}); }, "out-of-range odd node");
    expect_invalid([&] { engine.solve(Support{kBoundary}); }, "boundary in odd nodes");
    require(same_result(engine.solve(odd), expected), "invalid inputs changed a live context");
}

void check_wide_objective() {
    constexpr std::size_t count = 130;
    Support odd(count);
    std::iota(odd.begin(), odd.end(), 0);
    std::vector<MatchingEdge> edges;
    for (auto node : odd) {
        edges.push_back({node, kBoundary});
    }
    const auto topology = std::make_shared<const GraphTopology>(count, std::move(edges));
    MatchingEngine engine(topology, std::vector<double>(count, max_tick));
    const auto result = engine.solve(odd);
    const auto expected_score = static_cast<std::int64_t>(max_tick) * static_cast<std::int64_t>(count);
    require(result.feasible && result.edge_ids == odd
                && result.quantized_weight == expected_score,
            "large integer objective was truncated");
}

void check_wide_matching_path() {
    constexpr std::size_t edge_count = 200;
    std::vector<MatchingEdge> chain;
    Support forced_support(edge_count);
    std::iota(forced_support.begin(), forced_support.end(), 0);
    for (const auto id : forced_support) {
        chain.push_back({id, id + 1});
    }
    const auto topology = std::make_shared<const GraphTopology>(edge_count + 1, std::move(chain));
    MatchingEngine engine(topology, std::vector<double>(edge_count, max_tick));
    // Only the full chain has odd parity at both ends and even parity inside.
    const Support endpoints{0, edge_count};
    const auto result = engine.solve(endpoints);
    require(result.feasible && result.edge_ids == forced_support
                && result.quantized_weight == 3355443000LL && result.weight == 3355443000.0,
            "long matching path lost edge IDs or overflowed its objective");
    require(engine.solve(Support{}).edge_ids.empty(), "long path leaked solver state");
    require(same_result(engine.solve(endpoints), result), "long path was not repeatable");
}

}  // namespace

int main() {
    try {
        check_fixture({"empty graph", 0, {}, {}, {}});
        check_fixture({"only zero-support variables", 0,
                       {{kBoundary, kBoundary}, {kBoundary, kBoundary}},
                       {-1.75, 2.5}, {0.5, -0.25}});
        check_fixture({"isolated nodes", 3, {}, {}, {}});
        check_fixture({"signed boundary and zero columns", 1,
                       {{0, kBoundary}, {kBoundary, 0}, {kBoundary, kBoundary}, {kBoundary, kBoundary}},
                       {-2.5, -0.5, -2, 0}, {3.5, -0.125, 2, -0.875}});
        check_fixture({"disconnected components and boundary routes", 4,
                       {{0, 1}, {kBoundary, 0}, {1, kBoundary}, {2, 3}, {2, 3}, {0, 1},
                        {kBoundary, kBoundary}},
                       {2, 9, 3, 0, 0, 2, 4}, {40, 0.5, 1.5, -0.5, -0.5, -0.5, -0.25}});
        check_fixture({"closed graph and signed cycles", 4,
                       {{0, 1}, {1, 2}, {2, 0}, {2, 3}, {3, 1}},
                       {3, -4, -2, 1, 0}, {2, 2, 2, 1, 0}});
        check_parallel_ties();
        check_invalid_input_and_recovery();
        check_wide_objective();
        check_wide_matching_path();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
