// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <memory>
#include <span>
#include <string>
#include <vector>

#include "dem/model.h"
#include "dem/projection.h"

namespace chromalift {

struct ConditionalContext {
    std::string model_hash;
    Basis conditioned_basis;
    std::vector<std::size_t> conditioning_support;
    bool feasible;
    std::vector<ParityPrior> target_priors;
};

// Precomputes both partitions of the independent physical fault model.
class ConditionalPriorEngine final {
public:
    explicit ConditionalPriorEngine(const CompiledModel& model);
    ~ConditionalPriorEngine();

    ConditionalPriorEngine(const ConditionalPriorEngine&) = delete;
    ConditionalPriorEngine& operator=(const ConditionalPriorEngine&) = delete;

    // The support is in the conditioned sector's CSS source order. Returned
    // priors follow the opposite sector's CSS source order.
    ConditionalContext condition(Basis conditioned_basis,
                                 std::span<const std::size_t> conditioning_support) const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace chromalift
