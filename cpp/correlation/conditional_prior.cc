// SPDX-License-Identifier: Apache-2.0

#include "correlation/conditional_prior.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <functional>
#include <map>
#include <stdexcept>
#include <utility>

namespace chromalift {
namespace {

struct SharedParity {
    std::size_t target;
    ParityPrior intersection;
    ParityPrior remainder;
};

struct ConditionedGroup {
    ParityPrior prior;
    std::vector<SharedParity> shared;
};

struct Direction {
    std::vector<ConditionedGroup> conditioned;
    std::vector<ParityPrior> target_only;
};

std::size_t basis_index(Basis basis) {
    switch (basis) {
        case Basis::X:
            return 0;
        case Basis::Z:
            return 1;
    }
    throw std::invalid_argument("Conditioned sector basis must be X or Z");
}

Direction build_direction(const CompiledModel& model, std::size_t basis) {
    const auto& conditioned = model.projection.sectors[basis];
    const auto& target = model.projection.sectors[1 - basis];
    Direction direction;
    direction.target_only.resize(target.variables.size());
    const auto raw_prior = [&model](std::size_t raw) {
        return ParityPrior::from_probability(model.raw.faults.at(raw).probability);
    };
    for (std::size_t source = 0; source < target.variables.size(); ++source) {
        for (const auto raw : target.variables[source].raw_fault_ids) {
            if (conditioned.raw_to_variable.at(raw) == kNoIndex) {
                direction.target_only[source].add(raw_prior(raw));
            }
        }
    }

    direction.conditioned.reserve(conditioned.variables.size());
    for (const auto& variable : conditioned.variables) {
        ParityPrior free_remainder;
        std::map<std::size_t, ParityPrior> intersections;
        for (const auto raw : variable.raw_fault_ids) {
            const auto opposite = target.raw_to_variable.at(raw);
            if (opposite == kNoIndex) {
                free_remainder.add(raw_prior(raw));
            } else {
                intersections[opposite].add(raw_prior(raw));
            }
        }

        ConditionedGroup group{variable.prior, {}};
        group.shared.reserve(intersections.size());
        // Store the preceding groups and the target-free remainder first.
        // Add the succeeding groups in reverse order without dividing by a parity factor.
        auto prefix = free_remainder;
        for (const auto& [source, prior] : intersections) {
            group.shared.push_back({source, prior, prefix});
            prefix.add(prior);
        }
        ParityPrior suffix;
        for (auto it = group.shared.rbegin(); it != group.shared.rend(); ++it) {
            it->remainder.add(suffix);
            suffix.add(it->intersection);
        }
        direction.conditioned.push_back(std::move(group));
    }
    return direction;
}

// Keep tiny but positive conditional contributions until the final target prior.
struct WideParity {
    long double minority;
    bool inverted;

    void add(WideParity other) {
        minority = std::fma(1.0L - 2.0L * minority, other.minority, minority);
        inverted = minority < 0.5L && inverted != other.inverted;
    }

    ParityPrior narrow() const {
        const double result = static_cast<double>(minority);
        if (result == 0 && minority > 0) {
            throw std::underflow_error("Conditional minority probability is below the supported double range");
        }
        return {result, result < 0.5 && inverted};
    }
};

long double probability_mass(ParityPrior prior, bool odd) {
    const auto minority = static_cast<long double>(prior.minority);
    return odd == prior.inverted ? 1.0L - minority : minority;
}

long double joint_mass(long double first, long double second) {
    const auto mass = first * second;
    if (mass == 0 && first > 0 && second > 0) {
        throw std::underflow_error("Conditional joint probability is below the supported long double range");
    }
    return mass;
}

WideParity condition_intersection(const SharedParity& shared, bool conditioned_odd) {
    // The remaining faults must supply the XOR difference to the fixed parity.
    // These two positive joint masses avoid cancellation when that parity is rare.
    const auto even = joint_mass(probability_mass(shared.intersection, false),
                                 probability_mass(shared.remainder, conditioned_odd));
    const auto odd = joint_mass(probability_mass(shared.intersection, true),
                                probability_mass(shared.remainder, !conditioned_odd));
    const auto total = even + odd;
    if (total == 0) {
        throw std::logic_error("Conditional parity partition disagrees with conditioned group feasibility");
    }
    const auto less_likely = std::min(even, odd);
    const auto minority = less_likely / total;
    if (minority == 0 && less_likely > 0) {
        throw std::underflow_error("Conditional normalization underflowed in long double");
    }
    return {minority, odd > even};
}

}  // namespace

struct ConditionalPriorEngine::Impl {
    explicit Impl(const CompiledModel& model)
        : model_hash(model.model_hash), directions{build_direction(model, 0), build_direction(model, 1)} {}

    const std::string model_hash;
    const std::array<Direction, 2> directions;
};

ConditionalPriorEngine::ConditionalPriorEngine(const CompiledModel& model)
    : impl_(std::make_unique<Impl>(model)) {}

ConditionalPriorEngine::~ConditionalPriorEngine() = default;

ConditionalContext ConditionalPriorEngine::condition(
    Basis conditioned_basis, std::span<const std::size_t> conditioning_support) const {
    const auto& direction = impl_->directions[basis_index(conditioned_basis)];
    const auto count = direction.conditioned.size();
    if ((!conditioning_support.empty() && conditioning_support.back() >= count) ||
        std::adjacent_find(conditioning_support.begin(), conditioning_support.end(), std::greater_equal<>()) !=
            conditioning_support.end()) {
        throw std::invalid_argument("Expected sorted unique conditioning CSS source IDs in range");
    }

    ConditionalContext context{impl_->model_hash, conditioned_basis,
                               {conditioning_support.begin(), conditioning_support.end()}, true, {}};
    std::vector<bool> parity(count);
    for (const auto index : conditioning_support) {
        parity[index] = true;
    }
    for (std::size_t index = 0; index < count; ++index) {
        const auto prior = direction.conditioned[index].prior;
        if (prior.minority == 0 && prior.inverted != parity[index]) {
            context.feasible = false;
            return context;
        }
    }

    std::vector<WideParity> target;
    target.reserve(direction.target_only.size());
    for (const auto prior : direction.target_only) {
        target.push_back({prior.minority, prior.inverted});
    }
    for (std::size_t index = 0; index < count; ++index) {
        for (const auto& shared : direction.conditioned[index].shared) {
            target[shared.target].add(condition_intersection(shared, parity[index]));
        }
    }
    context.target_priors.reserve(target.size());
    for (const auto prior : target) {
        context.target_priors.push_back(prior.narrow());
    }
    return context;
}

}  // namespace chromalift
