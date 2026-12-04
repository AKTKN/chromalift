// SPDX-License-Identifier: Apache-2.0

#include "correlation/conditional_search.h"

#include <algorithm>
#include <functional>
#include <optional>
#include <stdexcept>
#include <utility>

namespace chromalift {

ConditionalCandidates generate_conditional(const CompiledModel& model, ConditionalContext context,
                                           std::span<const std::uint8_t> target_syndrome,
                                           std::span<const Candidate> seeds, const ReliftPolicy& policy,
                                           bool capture_attempts) {
    if (policy.beam_width == 0) {
        throw std::invalid_argument("Beam width must be positive");
    }
    if (model.model_hash != context.model_hash) {
        throw std::invalid_argument("Conditional context belongs to a different compiled model");
    }
    const auto conditioned = static_cast<std::size_t>(context.conditioned_basis);
    if (conditioned >= model.projection.sectors.size()) {
        throw std::invalid_argument("Conditional context requires an X or Z conditioning basis");
    }
    const auto& support = context.conditioning_support;
    const auto& conditioned_sector = model.projection.sectors[conditioned];
    if ((!support.empty() && support.back() >= conditioned_sector.variables.size()) ||
        std::ranges::adjacent_find(support, std::greater_equal<>()) != support.end()) {
        throw std::invalid_argument("Expected sorted unique conditioning support IDs in range");
    }
    const auto target = 1 - conditioned;
    const auto& target_sector = model.projection.sectors[target];
    if (target_syndrome.size() != target_sector.detector_ids.size() ||
        std::ranges::any_of(target_syndrome, [](auto bit) { return bit > 1; })) {
        throw std::invalid_argument("Expected a binary conditional syndrome in target-sector detector order");
    }

    ConditionalCandidates result{std::move(context), {}, {}, 0, 0, 0, {}};
    if (!result.context.feasible) {
        return result;
    }
    if (result.context.target_priors.size() != target_sector.variables.size()) {
        throw std::invalid_argument("Conditional context priors must align with all target CSS sources");
    }

    const auto& colors = model.colors[target];
    SectorDecoder decoder(target_sector, colors, {}, result.context.target_priors);
    std::optional<ReliftOperator> relift;
    if (policy.relift_depth > 0) {
        relift.emplace(decoder, colors, target_syndrome);
    }
    std::vector<Candidate> candidates;
    for (std::size_t color = 0; color < colors.size(); ++color) {
        auto attempt = decoder.generate(color, target_syndrome);
        ++result.stage1_calls;
        result.stage2_calls += attempt.lift_called;
        if (relift) {
            relift->remember(std::span(&attempt, 1));
        }
        if (attempt.candidate) {
            if (capture_attempts) {
                candidates.push_back(*attempt.candidate);
            } else {
                candidates.push_back(std::move(*attempt.candidate));
            }
        }
        if (capture_attempts) {
            result.attempts.push_back(std::move(attempt));
        }
    }
    for (const auto& seed : seeds) {
        if (auto candidate = decoder.rescore(seed, target_syndrome)) {
            candidates.push_back(std::move(*candidate));
        }
    }

    if (relift) {
        auto search = search_relift(std::move(candidates), policy, *relift);
        result.beam = std::move(search.beam);
        result.relift_iterations = search.iterations;
        result.relift = relift->stats();
        result.stage2_calls += result.relift.calls;
    } else {
        result.beam = top_beam(std::move(candidates), policy.beam_width);
    }
    return result;
}

}  // namespace chromalift
