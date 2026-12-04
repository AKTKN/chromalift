#include "search/beam.h"
#include "search/relift.h"

#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using chromalift::Basis;
using chromalift::Candidate;
using chromalift::ColorAttempt;
using chromalift::RawFault;
using chromalift::ReliftOperator;
using chromalift::ReliftPolicy;
using chromalift::SectorDecoder;
using chromalift::SupportPolicy;
using chromalift::build_color_decompositions;
using chromalift::make_global_dem;
using chromalift::project_css;
using chromalift::project_for_relift;
using chromalift::search_relift;
using chromalift::top_beam;
using Ids = std::vector<std::size_t>;

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

void check_cache_scoped_to_shot_and_prior_context() {
    const auto first = make_global_dem({{0, 0, 0, 0}}, {Basis::X},
                                       {{0.125, {0}, {0}, ""}, {0.25, {0}, {}, ""}});
    const auto second = make_global_dem({{0, 0, 0, 0}}, {Basis::X},
                                        {{0.25, {0}, {0}, ""}, {0.125, {0}, {}, ""}});
    const auto first_projection = project_css(first);
    const auto second_projection = project_css(second);
    const auto& first_sector = first_projection.sectors[0];
    const auto& second_sector = second_projection.sectors[0];
    const auto first_colors = build_color_decompositions(first, first_sector, SupportPolicy::Strict);
    const auto second_colors = build_color_decompositions(second, second_sector, SupportPolicy::Strict);
    SectorDecoder first_decoder(first_sector, first_colors);
    SectorDecoder second_decoder(second_sector, second_colors);
    const std::array<std::uint8_t, 1> odd{1};
    const std::array<std::uint8_t, 1> even{0};
    const Candidate parent{{0}, {0}, std::log(7.0), 1, 0};
    const Candidate alternate{{1}, {}, std::log(3.0), 1, 0};
    const Candidate empty{{}, {}, 0, 1, 0};

    require(project_for_relift(Ids{0}, first_colors[1]) == Ids{0}, "single source projection");
    require(project_for_relift(Ids{0, 1}, first_colors[1]) == Ids{}, "restriction XOR cancellation");
    ReliftOperator first_relift(first_decoder, first_colors, odd);
    ReliftOperator second_relift(second_decoder, second_colors, odd);
    ReliftOperator later_shot(first_decoder, first_colors, even);
    const auto a = first_relift.expand(parent, 0, 1);
    const auto b = second_relift.expand(parent, 0, 1);
    require(a && a->support == Ids{1} && a->observables.empty(), "first conditional lift objective");
    require(b && b->support == Ids{0} && b->observables == Ids{0}, "second conditional lift objective");
    require(first_relift.stats().calls == 1 && second_relift.stats().calls == 1,
            "prior contexts did not have independent cache misses");
    const auto repeated = first_relift.expand(alternate, 0, 2);
    require(repeated && repeated->support == a->support && repeated->relift_depth == 2
                && first_relift.stats().cache_hits == 1 && first_relift.stats().calls == 1,
            "equal projection failed to reuse the correction with current provenance");
    const auto c = later_shot.expand(empty, 0, 1);
    require(c && c->support.empty() && later_shot.stats().calls == 1
                && later_shot.stats().cache_hits == 0,
            "cache crossed shots sharing an empty projection");
}

void check_masked_source_requires_no_native_solve() {
    const auto original = make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 0}, {2, 0, 0, 1}}, {},
                                          {{0.125, {0, 1, 2}, {}, ""}});
    const auto projection = project_css(original);
    const auto& sector = projection.sectors[0];
    const auto colors = build_color_decompositions(original, sector, SupportPolicy::LeeCompatible);
    SectorDecoder decoder(sector, colors);
    const std::array<std::uint8_t, 3> odd{1, 1, 1};
    ReliftOperator op(decoder, colors, odd);
    const Candidate parent{{0}, {}, std::log(7.0), 1, 0};
    require(!project_for_relift(parent.support, colors[0]), "unsupported red projection");
    require(!op.expand(parent, 0, 1) && !op.expand(parent, 2, 1), "masked lift should be unavailable");
    require(op.stats().calls == 0 && op.stats().incompatible == 2 && op.stats().cache_hits == 0,
            "incompatible sources should be counted without native solves");
    const auto valid = op.expand(parent, 1, 1);
    require(valid && valid->support == Ids{0} && op.stats().calls == 1, "supported green lift");
}

void check_seeded_equal_cost_path() {
    // Newly enumerated tiny fixture. All active sources have probability 1/16.
    const std::vector<Ids> columns{{2, 6}, {0, 2, 4}, {6}, {3, 6}, {0, 1}, {4, 5},
                                   {4, 6}, {5}, {2}, {1, 5, 6}, {0, 6}, {1, 3}};
    std::vector<RawFault> faults;
    for (std::size_t i = 0; i < columns.size(); ++i) {
        faults.push_back({0.0625, columns[i], i == 0 ? Ids{0} : Ids{}, ""});
    }
    const auto dem = make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 1}, {2, 0, 0, 2},
                                      {3, 0, 0, 0}, {4, 0, 0, 1}, {5, 0, 0, 2}, {6, 0, 0, 0}},
                                     {Basis::X}, faults);
    const auto projection = project_css(dem);
    const auto& sector = projection.sectors[0];
    const auto colors = build_color_decompositions(dem, sector, SupportPolicy::Strict);
    SectorDecoder decoder(sector, colors);
    const std::array<std::uint8_t, 7> syndrome{0, 1, 1, 0, 1, 1, 1};
    std::vector<ColorAttempt> initial;
    std::vector<Candidate> seeds;
    for (std::size_t color = 0; color < 3; ++color) {
        initial.push_back(decoder.generate(color, syndrome));
        if (initial.back().candidate) {
            seeds.push_back(*initial.back().candidate);
        }
    }
    const auto unique = top_beam(seeds, 8);
    require(unique.size() == 2 && unique[0].support == Ids{1, 2, 9, 10}
                && unique[1].support == Ids{5, 7, 8, 9}, "exact witness seed beam");

    ReliftOperator op(decoder, colors, syndrome);
    op.remember(initial);
    const auto result = search_relift(seeds, ReliftPolicy{8, 2, true}, op, true);
    require(result.iterations == 2 && result.minimum_history.size() == 3
                && result.minimum_history[0] == result.minimum_history[1]
                && result.minimum_history[2] < result.minimum_history[1],
            "equal-cost alternate frontier did not open a second-layer improvement");
    require(result.beam.size() == 4 && result.beam[0].support == Ids{0, 6, 9}
                && result.beam[0].observables == Ids{0},
            "second-layer good support was not retained");
    require(op.stats().calls == 6 && op.stats().cache_hits == 9 && op.stats().incompatible == 0,
            "witness cache and work counts");
}

}  // namespace

int main() {
    try {
        check_cache_scoped_to_shot_and_prior_context();
        check_masked_source_requires_no_native_solve();
        check_seeded_equal_cost_path();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
