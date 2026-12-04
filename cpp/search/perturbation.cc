// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 PyMatching Contributors. Licensed under Apache-2.0.
// The seed mixing and stochastic weight law are adapted from
// AKTKN/PyMatching at 40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5,
// src/pymatching/sparse_blossom/driver/perturbation.cc. The ChromaLift
// implementation keeps fixed edges and their positions in the draw order.

#include "search/perturbation.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace chromalift {
namespace {

void validate_alpha(double alpha) {
    if (!(alpha >= 0 && alpha <= 1)) {
        throw std::invalid_argument("Stage 1 perturbation alpha must be finite and in [0, 1]");
    }
}

std::uint64_t splitmix64(std::uint64_t value) {
    value += 0x9E3779B97F4A7C15ULL;
    value = (value ^ (value >> 30)) * 0xBF58476D1CE4E5B9ULL;
    value = (value ^ (value >> 27)) * 0x94D049BB133111EBULL;
    return value ^ (value >> 31);
}

}  // namespace

std::size_t PerturbationConfig::effective_members() const {
    validate_alpha(alpha);
    if (ensemble_size == 0) {
        throw std::invalid_argument("Stage 1 ensemble size must be positive");
    }
    return alpha == 0 ? 1 : ensemble_size;
}

void validate_stage1_perturbation(std::span<const ParityPrior> priors, double alpha) {
    validate_alpha(alpha);
    if (alpha == 0) {
        return;
    }
    for (const auto prior : priors) {
        if (prior.minority == 0) {
            continue;
        }
        const auto probability = prior.probability();
        if (prior.inverted || probability * (1 + alpha) > 0.5) {
            throw std::invalid_argument(
                "Stage 1 perturbation requires stochastic edge priors with p*(1+alpha) <= 0.5");
        }
    }
}

std::mt19937_64 stage1_generator(std::uint64_t seed, std::uint64_t shot_id, std::uint64_t stream_id) {
    return std::mt19937_64(
        splitmix64(seed ^ splitmix64(shot_id) ^ splitmix64(stream_id + 0xD1B54A32D192ED03ULL)));
}

void sample_stage1_weights(std::span<const ParityPrior> priors, double alpha,
                           std::mt19937_64& generator, std::vector<double>& active_weights) {
    active_weights.clear();
    active_weights.reserve(priors.size());
    for (const auto prior : priors) {
        const auto uniform = static_cast<double>(generator() >> 11) * 0x1.0p-53;
        if (prior.minority != 0) {
            const auto probability = std::clamp(
                prior.probability() * (1 + alpha * (2 * uniform - 1)), 1e-14, 1 - 1e-14);
            active_weights.push_back(std::log((1 - probability) / probability));
        }
    }
}

}  // namespace chromalift
