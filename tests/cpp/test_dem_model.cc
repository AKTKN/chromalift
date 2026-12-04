#include "dem/color.h"
#include "dem/projection.h"

#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using chromalift::Basis;
using chromalift::ParityPrior;
using chromalift::SupportPolicy;
using chromalift::build_color_decompositions;
using chromalift::kBoundary;
using chromalift::kNoIndex;
using chromalift::make_global_dem;
using chromalift::project_css;
using Ids = std::vector<std::size_t>;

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

void check_parity_projection() {
    const auto dem = make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 5}, {2, 0, 0, 1}}, {Basis::Z, Basis::X},
                                    {{0.125, {2, 0, 0, 1}, {1, 0, 1}, "coupled"},
                                     {0.375, {2}, {0}, "observable-only-in-z"},
                                     {1, {0}, {1}, "certain"},
                                     {0.25, {0}, {1}, "odd-group"},
                                     {0.75, {1, 1}, {0, 0}, "empty-parity"}});
    require(dem.detectors[1].basis == Basis::Z && dem.detectors[1].color == 2,
            "Chromobius metadata basis/color projection");
    require(dem.faults[0].detectors == Ids{1, 2} && dem.faults[0].observables == Ids{0}
                && dem.faults[0].tag == "coupled",
            "raw repeated detector and observable parity or tag changed");
    require(dem.faults[4].detectors.empty() && dem.faults[4].observables.empty(),
            "empty-parity raw mechanism lost");

    const auto projection = project_css(dem);
    const auto& x = projection.sectors[0];
    const auto& z = projection.sectors[1];
    require(x.detector_ids == Ids{0, 2} && z.detector_ids == Ids{1}, "sector detector permutation");
    require(x.observable_ids == Ids{1} && z.observable_ids == Ids{0}, "observable sector assignment");
    require(x.raw_to_variable == Ids{0, 0, 1, 1, kNoIndex}, "X raw grouping");
    require(z.raw_to_variable == Ids{0, 1, kNoIndex, kNoIndex, kNoIndex}, "Z raw grouping");
    require(x.variables.size() == 2 && z.variables.size() == 2, "projected widths");
    require(x.variables[0].raw_fault_ids == Ids{0, 1} && x.variables[0].detectors == Ids{1}
                && x.variables[0].prior.probability() == 0.40625,
            "independent X detector-group marginal");
    require(x.variables[1].observables == Ids{1} && x.variables[1].prior.probability() == 0.75,
            "deterministic endpoint combined with stochastic source");
    require(z.variables[1].detectors.empty() && z.variables[1].observables == Ids{0},
            "opposite-sector observable-only projected variable");

    const auto colors = build_color_decompositions(dem, x, SupportPolicy::Strict);
    const auto& red = colors[0];
    require(red.restriction_detector_ids == Ids{1} && red.lift_detector_ids == Ids{0},
            "red graph detector row maps");
    require(red.stage1_topology->num_nodes() == 1 && red.stage1_topology->edges().size() == 1,
            "red restriction graph dimensions");
    require(red.stage1_topology->edges()[0].first == 0 && red.stage1_topology->edges()[0].second == kBoundary,
            "restriction singleton boundary");
    require(red.source_to_stage1 == Ids{0, kNoIndex} && red.stage2_to_source == Ids{0, 1},
            "red source and reverse lift mapping");
    const auto& lift = red.stage2_topology->edges();
    require(lift.size() == 2 && lift[0].first == 1 && lift[0].second == kBoundary
                && lift[1].first == 0 && lift[1].second == kBoundary,
            "red auxiliary and physical lift boundaries");
}

void check_rejection_and_support_masks() {
    const std::vector<std::vector<double>> coordinates{{0, 0, 0, 0}, {1, 0, 0, 0}, {2, 0, 0, 1}};
    for (double invalid : {std::numeric_limits<double>::quiet_NaN(),
                           std::numeric_limits<double>::infinity(), -0.1, 1.1}) {
        expect_invalid([&] { make_global_dem(coordinates, {}, {{invalid, {0}, {}, ""}}); },
                       "prior");
    }
    expect_invalid([&] { make_global_dem(coordinates, {}, {{0.125, {3}, {}, ""}}); },
                   "out-of-range detector");
    expect_invalid([&] { make_global_dem(coordinates, {}, {{0.125, {}, {0}, ""}}); },
                   "out-of-range observable");
    const auto dem = make_global_dem(coordinates, {}, {{0.125, {0, 1, 2}, {}, ""}});
    const auto projection = project_css(dem);
    const auto& x = projection.sectors[0];
    expect_invalid([&] { build_color_decompositions(dem, x, SupportPolicy::Strict); },
                   "strict non-graphlike source");
    const auto colors = build_color_decompositions(dem, x, SupportPolicy::LeeCompatible);
    require(colors[0].source_to_stage2 == Ids{kNoIndex} && colors[1].source_to_stage2 == Ids{0}
                && colors[2].source_to_stage2 == Ids{kNoIndex},
            "two reds and one green only fit the green graph");
    require(dem.faults.size() == 1 && dem.faults[0].detectors == Ids{0, 1, 2},
            "masked source was lost from unfiltered provenance");
}

void check_endpoint_oracle() {
    auto odd = ParityPrior::from_probability(1);
    odd.add(ParityPrior::from_probability(1e-210));
    require(odd.inverted && odd.minority == 1e-210 && std::isfinite(odd.log_odds())
                && odd.log_odds() < 0,
            "near-one probability lost its minority mass or finite cost");
}

}  // namespace

int main() {
    try {
        check_parity_projection();
        check_rejection_and_support_masks();
        check_endpoint_oracle();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
