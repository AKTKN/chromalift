#include "correlation/conditional_prior.h"
#include "correlation/conditional_search.h"

#include <algorithm>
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
using chromalift::CompiledModel;
using chromalift::ConditionalPriorEngine;
using chromalift::ReliftPolicy;
using chromalift::SupportPolicy;
using chromalift::generate_conditional;
using chromalift::make_global_dem;
using Ids = std::vector<std::size_t>;

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

void check_rare_conjunction() {
    const CompiledModel model(
        make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 1}, {2, 0, 0, 3}, {3, 0, 0, 4}}, {},
                        {{1e-250, {0, 2}, {}, ""}, {2e-250, {0, 3}, {}, ""},
                         {1e-260, {1, 2}, {}, ""}, {2e-260, {1}, {}, ""}}),
        SupportPolicy::Strict, std::string(64, 'a'), std::string(64, 'b'));
    const ConditionalPriorEngine engine(model);
    const auto first = engine.condition(Basis::X, Ids{0, 1});
    // The joint event has probability about 9e-510. Its two conditioned
    // groups still have finite conditional masses; each first subgroup's
    // odd probability tends to 1/3 because double faults are negligible.
    require(first.feasible && first.target_priors.size() == 2, "rare context was marked impossible");
    require(std::abs(first.target_priors[0].probability() - 4.0 / 9) < 2e-15
                && std::abs(first.target_priors[1].probability() - 2.0 / 3) < 2e-15,
            "rare posterior differs from independent subgroup conditioning");
}

void check_forced_signed_candidates_and_context_association() {
    const CompiledModel model(
        make_global_dem({{0, 0, 0, 0}, {1, 0, 0, 1}, {2, 0, 0, 2},
                         {3, 0, 0, 3}, {4, 0, 0, 4}, {5, 0, 0, 5}}, {Basis::Z},
                        {{0.2, {0, 3}, {}, ""}, {0.15, {1, 3}, {0}, ""},
                         {0.375, {2, 4}, {}, ""}, {0.125, {2, 4}, {0}, ""},
                         {0.5, {5}, {}, ""}, {0.125, {4, 5}, {}, ""}, {0.75, {}, {0}, ""}}),
        SupportPolicy::Strict, std::string(64, 'a'), std::string(64, 'b'));
    const ConditionalPriorEngine engine(model);
    const auto left = engine.condition(Basis::X, Ids{0, 2});
    const auto right = engine.condition(Basis::X, Ids{1, 2});
    require(left.feasible && right.feasible && left.target_priors.size() == 7,
            "two feasible target contexts expected");
    require(left.target_priors[0].probability() == 1 && left.target_priors[1].probability() == 0
                && right.target_priors[0].probability() == 0 && right.target_priors[1].probability() == 1,
            "distinct hypotheses failed to set the correct fixed source");
    require(std::abs(left.target_priors[2].probability() - 21.0 / 26) < 2e-15
                && left.target_priors[2].log_odds() < 0,
            "conditional high probability was clipped");
    const std::array<std::uint8_t, 3> syndrome{1, 1, 0};
    Candidate valid_seed{};
    valid_seed.support = Ids{0, 3, 6};
    Candidate excluded_seed{};
    excluded_seed.support = Ids{1, 2, 6};
    const std::array<Candidate, 2> seeds{valid_seed, excluded_seed};
    const auto out_left = generate_conditional(model, left, syndrome, seeds, ReliftPolicy{8, 2, true}, true);
    const auto out_right = generate_conditional(model, right, syndrome, {}, ReliftPolicy{8, 2, true}, true);
    const auto repeated = generate_conditional(model, left, syndrome, {}, ReliftPolicy{8, 2, true}, true);
    require(out_left.context.conditioning_support == Ids{0, 2}
                && out_right.context.conditioning_support == Ids{1, 2},
            "conditional candidates lost the conditioning-support identity");
    require(out_left.stage1_calls == 3 && out_right.stage1_calls == 3, "conditional Stage 1 work bound");
    require(!out_left.beam.empty() && !out_right.beam.empty() && !repeated.beam.empty(),
            "valid signed lifts were lost");
    const auto& l = out_left.beam.front();
    const auto& r = out_right.beam.front();
    require(l.support == Ids{0, 2, 6} && l.observables == Ids{0}, "left signed and forced optimum");
    require(r.support == Ids{1, 2, 6} && r.observables.empty(), "right signed and forced optimum");
    require(repeated.beam.front().support == l.support, "later context contaminated earlier graph weights");
    require(std::abs(l.css_score - (std::log(5.0 / 21) + std::log(1.0 / 3))) < 2e-14,
            "signed finite score with forced bits omitted");
    require(std::ranges::none_of(out_left.beam, [&](const Candidate& item) {
                return item.support == excluded_seed.support;
            }), "forbidden old seed remained in the conditional beam");
}

}  // namespace

int main() {
    try {
        check_rare_conjunction();
        check_forced_signed_candidates_and_context_association();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
