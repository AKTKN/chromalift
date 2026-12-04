#include "matching/matching.h"
#include "matching/prior_matching.h"
#include "search/perturbation.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using chromalift::GraphTopology;
using chromalift::MatchingEdge;
using chromalift::MatchingEngine;
using chromalift::MatchingResult;
using chromalift::ParityPrior;
using chromalift::PerturbationConfig;
using chromalift::PriorMatcher;
using chromalift::kBoundary;
using chromalift::sample_stage1_weights;
using chromalift::stage1_generator;
using chromalift::validate_stage1_perturbation;

constexpr std::array<std::uint64_t, 6> initial_words{
    0x4d43189ef2b114a8ULL, 0x490609c1625a2108ULL, 0x008434b91e147a87ULL,
    0xab92a6d85f50a969ULL, 0xc1a6d5b3eac8fc84ULL, 0x834751364fbb86d3ULL,
};
constexpr std::array<std::uint64_t, 6> high_words{
    0x5e00d2494fb81749ULL, 0x9602351344df8192ULL, 0x874a80e5c09d235aULL,
    0xb74f47a3ea73620dULL, 0xa41ef936810e944bULL, 0x3e525ebfde7fa9c0ULL,
};

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

void check_known_words_and_fixed_slots() {
    // Vectors obtained from the independent reference at fork 40ef9296.
    auto first = stage1_generator(0, 0, 0);
    for (const auto word : initial_words) {
        require(first() == word, "stage-1 low-ID MT19937-64 vector");
    }
    auto high = stage1_generator(std::numeric_limits<std::uint64_t>::max(),
                                std::numeric_limits<std::int64_t>::max(), 5);
    for (const auto word : high_words) {
        require(high() == word, "stage-1 high-ID MT19937-64 vector");
    }

    const std::array<double, 5> probability{0, 0.08, 1, 0.25, 1e-20};
    std::vector<ParityPrior> priors;
    for (const double p : probability) {
        priors.push_back(ParityPrior::from_probability(p));
    }
    validate_stage1_perturbation(priors, 1);
    auto generator = stage1_generator(0, 0, 0);
    std::vector<double> actual;
    sample_stage1_weights(priors, 1, generator, actual);
    require(actual.size() == 3, "fixed edges were present in the active weights");
    const std::array<std::size_t, 3> active{1, 3, 4};
    for (std::size_t i = 0; i < active.size(); ++i) {
        const auto index = active[i];
        const double u = std::ldexp(static_cast<double>(initial_words[index] >> 11), -53);
        const double p = std::max(1e-14, probability[index] * (2 * u));
        require(std::abs(actual[i] - std::log((1 - p) / p)) < 2e-14,
                "sampled law or fixed-edge draw order");
    }
    require(generator() == initial_words[5], "fixed edges did not consume their draw");
    require(PerturbationConfig{12, 0, 0}.effective_members() == 1, "alpha-zero ablation");
}

bool equal(const MatchingResult& left, const MatchingResult& right) {
    return left.feasible == right.feasible && left.edge_ids == right.edge_ids
        && left.quantized_weight == right.quantized_weight && left.weight == right.weight;
}

void check_live_workspace_and_fresh_matching() {
    const std::vector<MatchingEdge> edges{{0, kBoundary}, {0, 1}, {1, kBoundary}};
    const auto topology = std::make_shared<const GraphTopology>(2, edges);
    const std::vector<ParityPrior> base{ParityPrior::from_probability(0.08),
                                       ParityPrior::from_probability(0.14),
                                       ParityPrior::from_probability(0.12)};
    PriorMatcher reused(topology, base);
    const std::vector<std::size_t> odd{0};
    const auto baseline = reused.solve(odd);
    const auto builds = reused.workspace_builds();
    require(builds != 0, "missing observable workspace construction count");

    for (const auto shot : std::array<std::uint64_t, 3>{0, 1ULL << 47, 0}) {
        auto generator = stage1_generator(0, shot, 0);
        for (std::size_t member = 1; member < 12; ++member) {
            std::vector<double> weights;
            sample_stage1_weights(base, 1, generator, weights);
            reused.set_active_weights(weights);
            const auto fresh_topology = std::make_shared<const GraphTopology>(2, edges);
            MatchingEngine fresh(fresh_topology, weights);
            require(equal(reused.solve(odd), fresh.solve(odd)), "dynamic and fresh graph disagree");
            require(reused.workspace_builds() == builds, "reweighting rebuilt the matching workspace");
        }
        reused.restore_base_weights();
        require(equal(reused.solve(odd), baseline), "original weights not restored");
    }
}

}  // namespace

int main() {
    try {
        check_known_words_and_fixed_slots();
        check_live_workspace_and_fresh_matching();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
