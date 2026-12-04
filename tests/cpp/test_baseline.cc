#include "decoder/baseline.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using chromalift::Basis;
using chromalift::Candidate;
using chromalift::SectorDecoder;
using chromalift::SupportPolicy;
using chromalift::better_candidate;
using chromalift::build_color_decompositions;
using chromalift::make_global_dem;
using chromalift::project_css;
using chromalift::select_lee_shared_color;
using Ids = std::vector<std::size_t>;
using Syndrome = std::array<std::uint8_t, 3>;

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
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

void check_direct_lifting_fibers() {
    const auto dem = make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 1}, {2, 0, 0, 2}}, {Basis::X},
                                    {{0.01, {0, 1}, {0}, ""}, {0.2, {1, 2}, {}, ""},
                                     {0.25, {2}, {}, ""}});
    const auto projection = project_css(dem);
    const auto& sector = projection.sectors[0];
    const auto colors = build_color_decompositions(dem, sector, SupportPolicy::Strict);
    SectorDecoder decoder(sector, colors);
    const std::array<std::array<bool, 3>, 3> incidence{{{true, true, false},
                                                        {false, true, true},
                                                        {false, false, true}}};
    const std::array<double, 3> log_odds{std::log(99.0), std::log(4.0), std::log(3.0)};
    const double scale = ((1 << 24) - 1) / *std::max_element(log_odds.begin(), log_odds.end());

    // Red projection maps each CSS variable to its own restriction edge.
    // Fixing a restriction support therefore uniquely fixes the raw CSS bits.
    for (std::size_t bits = 0; bits < 8; ++bits) {
        Ids support;
        Syndrome measured{};
        std::int64_t ticks = 0;
        double score = 0;
        for (std::size_t source = 0; source < 3; ++source) {
            if ((bits >> source) & 1) {
                support.push_back(source);
                for (std::size_t row = 0; row < measured.size(); ++row) {
                    measured[row] ^= incidence[source][row];
                }
                ticks += std::llround(log_odds[source] * scale);
                score += log_odds[source];
            }
        }

        for (std::size_t mask = 0; mask < 8; ++mask) {
            Syndrome syndrome{};
            for (std::size_t row = 0; row < syndrome.size(); ++row) {
                syndrome[row] = (mask >> row) & 1;
            }
            const auto result = decoder.lift(0, syndrome, support);
            require(result.has_value() == (syndrome == measured), "direct fiber feasibility");
            if (result) {
                require(result->support == support && result->lift_weight == ticks,
                        "unique lift support or integer objective");
                require(result->observables == (bits & 1 ? Ids{0} : Ids{}), "lift observable parity");
                require(std::abs(result->css_score - score) < 2e-14, "lift CSS score");
            }
        }
    }

    const Syndrome shot{1, 1, 0};
    const auto red = decoder.generate(0, shot);
    require(red.restriction_feasible && red.restriction_edges == Ids{1, 2} && !red.candidate,
            "expected red restriction fits and its lift fails");
    const auto green = decoder.generate(1, shot);
    require(green.candidate && green.candidate->support == Ids{0}, "green alternative fits");
    expect_invalid([&] { decoder.generate(0, Syndrome{2, 0, 0}); }, "nonbinary syndrome");
    expect_invalid([&] { decoder.lift(0, shot, Ids{3}); }, "restriction edge ID");
    const auto repeated = decoder.generate(1, shot);
    require(repeated.candidate && repeated.candidate->support == Ids{0}, "workspace recovery");
}

void check_tie_order() {
    const Candidate lower_score{{3}, {}, 1.0, 2, 22};
    const Candidate higher_score{{0}, {}, 2.0, 0, 11};
    const Candidate lower_support{{0}, {}, 1.0, 1, 63};
    const Candidate lower_color{{0}, {}, 1.0, 0, 87};
    require(better_candidate(lower_score, higher_score), "raw CSS score precedes the graph objective");
    require(better_candidate(lower_support, lower_score), "support breaks a CSS score tie");
    require(better_candidate(lower_color, lower_support), "color breaks a support tie");
    require(!better_candidate(lower_color, lower_color), "candidate comparison is a strict order");
}

void check_shared_color_selection() {
    // The independent X and Z optima are red and green. Counting solver ticks
    // without accounting for the unequal scales would pick red for both.
    constexpr double x_scale = 100;
    constexpr double z_scale = 10;
    const std::array<int, 3> x_ticks{100, 400, 300};
    const std::array<int, 3> z_ticks{80, 10, 40};
    std::array<std::optional<double>, 3> combined;
    for (std::size_t color = 0; color < combined.size(); ++color) {
        combined[color] = x_ticks[color] / x_scale + z_ticks[color] / z_scale;
    }
    require(combined == std::array<std::optional<double>, 3>{9, 5, 7}, "combined physical weights");
    require(select_lee_shared_color(combined) == 1, "shared minimum differs from independent minima");

    const Candidate red{{3}, {}, 5, 0, 50};
    const Candidate green{{0}, {}, 5, 1, 50};
    require(better_candidate(green, red), "lexicographic support prefers green");
    require(select_lee_shared_color({5, 5, 5}) == 0, "equal shared objectives prefer red");
    require(select_lee_shared_color({1, 4, 3}) == 0, "empty sector contributes zero");
    require(select_lee_shared_color({std::nullopt, 5, 5}) == 1, "skip infeasible red and prefer green");
    require(!select_lee_shared_color({}), "no feasible shared color");
}

}  // namespace

int main() {
    try {
        check_direct_lifting_fibers();
        check_tie_order();
        check_shared_color_selection();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
