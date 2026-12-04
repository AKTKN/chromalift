#include "scoring/joint_scorer.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using chromalift::Basis;
using chromalift::CompiledModel;
using chromalift::JointScorer;
using chromalift::RawFault;
using chromalift::SupportPolicy;
using chromalift::make_global_dem;
using Ids = std::vector<std::size_t>;

struct Mechanism {
    double p;
    int x;
    int z;
};

constexpr std::array<Mechanism, 12> mechanisms{{
    {0.125, 0, 0}, {0.875, 0, 0}, {0.25, 0, 1}, {0.5, 1, 0},
    {0.125, 1, -1}, {0.625, -1, 1}, {1, 2, -1}, {0, -1, 2},
    {0.75, -1, -1}, {1, -1, -1}, {0.25, -1, -1}, {0.5, -1, -1},
}};

struct Minimum {
    std::int64_t ticks;
    std::vector<Ids> supports;
};

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template <typename Operation>
void expect_invalid(Operation operation, const std::string& context) {
    try {
        operation();
    } catch (const std::invalid_argument&) {
        return;
    }
    throw std::runtime_error("accepted invalid " + context);
}

double stochastic_weight(double p) {
    if (p == 0 || p == 1) {
        return 0;
    }
    const double minority = std::min(p, 1 - p);
    const double log_odds = std::log1p(-minority) - std::log(minority);
    return p > 0.5 ? -log_odds : log_odds;
}

std::size_t css_bit(int id) {
    return id < 0 ? 0 : std::size_t{1} << id;
}

Ids support_from_bits(std::size_t bits) {
    Ids output;
    for (std::size_t i = 0; i < 3; ++i) {
        if ((bits >> i) & 1) {
            output.push_back(i);
        }
    }
    return output;
}

void check_all_joint_parity_pairs() {
    std::vector<RawFault> raw_faults;
    std::vector<double> weights;
    double maximum = 0;
    for (const auto& mechanism : mechanisms) {
        RawFault raw{mechanism.p, {}, {}, ""};
        if (mechanism.x >= 0) {
            raw.detectors.push_back(static_cast<std::size_t>(mechanism.x));
        }
        if (mechanism.z >= 0) {
            raw.detectors.push_back(3 + static_cast<std::size_t>(mechanism.z));
        }
        if (mechanism.z == 0) {
            raw.observables.push_back(0);
        }
        if (mechanism.x == 0) {
            raw.observables.push_back(1);
        }
        raw_faults.push_back(raw);
        weights.push_back(stochastic_weight(mechanism.p));
        maximum = std::max(maximum, std::abs(weights.back()));
    }
    const auto scale = static_cast<double>((1 << 24) - 1) / maximum;
    std::array<std::array<std::optional<Minimum>, 8>, 8> minima;
    // Exhaust every physical support. Feasibility is fixed fault bits plus
    // the observed X/Z parities, without doing any graph reduction.
    for (std::size_t bits = 0; bits < (std::size_t{1} << mechanisms.size()); ++bits) {
        std::size_t x = 0;
        std::size_t z = 0;
        std::int64_t score = 0;
        bool permitted = true;
        Ids support;
        for (std::size_t id = 0; id < mechanisms.size(); ++id) {
            const bool chosen = ((bits >> id) & 1) != 0;
            const auto& mechanism = mechanisms[id];
            permitted = permitted && (!chosen || mechanism.p != 0) && (chosen || mechanism.p != 1);
            if (chosen) {
                x ^= css_bit(mechanism.x);
                z ^= css_bit(mechanism.z);
                score += std::llround(weights[id] * scale);
                support.push_back(id);
            }
        }
        if (permitted) {
            auto& best = minima[x][z];
            if (!best || score < best->ticks) {
                best = Minimum{score, {}};
            }
            if (score == best->ticks) {
                best->supports.push_back(support);
            }
        }
    }

    const CompiledModel model(
        make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 1}, {2, 0, 0, 2},
                         {3, 0, 0, 3}, {4, 0, 0, 4}, {5, 0, 0, 5}},
                        {Basis::Z, Basis::X}, raw_faults),
        SupportPolicy::Strict, std::string(64, '1'), std::string(64, '2'));
    JointScorer scorer(model);
    require(scorer.weight_scale() == scale, "signed raw graph quantization scale");
    const auto initial_builds = scorer.workspace_builds();

    for (std::size_t x = 0; x < 8; ++x) {
        for (std::size_t z = 0; z < 8; ++z) {
            std::array<std::uint8_t, 6> syndrome{};
            for (std::size_t i = 0; i < 3; ++i) {
                syndrome[i] = (x >> i) & 1;
                syndrome[i + 3] = (z >> i) & 1;
            }
            const auto reconstructed = scorer.score(support_from_bits(x), support_from_bits(z), syndrome);
            const auto& expected = minima[x][z];
            require(reconstructed.feasible == expected.has_value(), "pair feasibility");
            if (!expected) {
                require(reconstructed.raw_support.empty() && reconstructed.observables.empty(),
                        "infeasible pair leaked a previous witness");
                continue;
            }
            require(reconstructed.quantized_weight == expected->ticks, "raw integer optimum");
            const auto& found = reconstructed.raw_support;
            require(std::ranges::find(expected->supports, found) != expected->supports.end(),
                    "raw reconstruction did not match either input parity or the optimum");
            double raw_score = 0;
            for (const auto edge : found) {
                raw_score += weights[edge];
            }
            require(std::abs(reconstructed.score - raw_score) < 2e-14, "floating raw score");
            Ids logicals;
            if (z & 1) {
                logicals.push_back(0);
            }
            if (x & 1) {
                logicals.push_back(1);
            }
            require(reconstructed.observables == logicals, "original observable order and parity");
        }
    }
    require(scorer.workspace_builds() == initial_builds, "reuse of the raw matching workspace");
    const std::array<std::uint8_t, 6> zero{};
    expect_invalid([&] { scorer.score(Ids{0, 0}, Ids{}, zero); }, "duplicate CSS source");
    expect_invalid([&] { scorer.score(Ids{}, Ids{3}, zero); }, "out-of-range CSS source");
    expect_invalid([&] { scorer.score(Ids{}, Ids{}, std::array<std::uint8_t, 6>{2}); }, "syndrome bit");
    expect_invalid([&] { scorer.score(Ids{}, Ids{}, std::array<std::uint8_t, 5>{}); }, "syndrome width");
}

void check_quantization_can_break_a_real_weight_tie_break_differently() {
    const CompiledModel model(
        make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 3}}, {},
                        {{0.125, {0, 1}, {}, ""}, {0.125 + 1e-10, {0, 1}, {}, ""}}),
        SupportPolicy::Strict, std::string(64, '1'), std::string(64, '2'));
    JointScorer scorer(model);
    const auto result = scorer.score(Ids{0}, Ids{0}, std::array<std::uint8_t, 2>{1, 1});
    require(result.feasible && result.raw_support == Ids{0}, "quantized parallel tie uses first label");
    require(result.quantized_weight == (1 << 24) - 1, "parallel tie integer objective");
    require(result.score > stochastic_weight(0.125 + 1e-10), "declared raw score must identify selected support");
}

}  // namespace

int main() {
    try {
        check_all_joint_parity_pairs();
        check_quantization_can_break_a_real_weight_tie_break_differently();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
