// SPDX-License-Identifier: Apache-2.0

#include "search/joint_search.h"

#include <algorithm>
#include <map>
#include <stdexcept>
#include <tuple>
#include <utility>

#include "correlation/conditional_search.h"

namespace chromalift {
namespace {

using ScoreCache = std::map<PairSupports, JointScore>;
using RankedPairs = std::vector<ScoreCache::value_type*>;

void prune_pairs(RankedPairs& pairs, std::size_t width) {
    std::ranges::sort(pairs, [](const auto* first, const auto* second) {
        return std::tie(first->second.score, first->first) < std::tie(second->second.score, second->first);
    });
    pairs.erase(std::unique(pairs.begin(), pairs.end()), pairs.end());
    pairs.resize(std::min(width, pairs.size()));
}

std::vector<PairSupports> beam_supports(const RankedPairs& beam) {
    std::vector<PairSupports> supports;
    supports.reserve(beam.size());
    for (const auto* pair : beam) {
        supports.push_back(pair->first);
    }
    return supports;
}

std::vector<const std::vector<std::size_t>*> choose_hypotheses(const RankedPairs& parents,
                                                               std::size_t conditioned, std::size_t width) {
    std::vector<const std::vector<std::size_t>*> hypotheses;
    for (const auto* parent : parents) {
        const auto& support = parent->first.sectors[conditioned];
        if (std::ranges::none_of(hypotheses, [&support](const auto* selected) { return *selected == support; })) {
            hypotheses.push_back(&support);
            if (hypotheses.size() == width) {
                break;
            }
        }
    }
    return hypotheses;
}

}  // namespace

JointSearchResult search_joint(const CompiledModel& model, JointScorer& scorer, const ConditionalPriorEngine* priors,
                               const std::array<std::vector<Candidate>, 2>& initial,
                               const std::array<std::vector<std::uint8_t>, 2>& sector_syndromes,
                               std::span<const std::uint8_t> raw_syndrome, const ReliftPolicy& relift_policy,
                               const JointPolicy& joint_policy, bool trace) {
    if (relift_policy.beam_width == 0 || joint_policy.correlation_beam_width == 0) {
        throw std::invalid_argument("Joint and correlation beam widths must be positive");
    }
    if (joint_policy.correlation_rounds > 0 && priors == nullptr) {
        throw std::invalid_argument("Joint correlation requires a conditional prior engine");
    }
    if (std::ranges::any_of(initial, [&](const auto& sector) { return sector.size() > relift_policy.beam_width; })) {
        throw std::invalid_argument("Initial sector beams exceed the joint beam width");
    }

    JointSearchResult result;
    auto& stats = result.stats;
    ScoreCache cache;
    const auto consider = [&](RankedPairs& candidates, PairSupports supports) {
        const auto [entry, inserted] = cache.try_emplace(std::move(supports));
        if (inserted) {
            entry->second = scorer.score(entry->first.sectors[0], entry->first.sectors[1], raw_syndrome);
            ++stats.score_calls;
            stats.infeasible_pairs += !entry->second.feasible;
        } else {
            ++stats.cache_hits;
        }
        if (entry->second.feasible) {
            candidates.push_back(&*entry);
        }
    };

    RankedPairs beam;
    for (const auto& x : initial[0]) {
        for (const auto& z : initial[1]) {
            ++stats.initial_pairs;
            consider(beam, {{x.support, z.support}});
        }
    }
    prune_pairs(beam, relift_policy.beam_width);
    if (trace) {
        result.initial_beam = beam_supports(beam);
    }
    if (beam.empty()) {
        return result;
    }

    const ReliftPolicy conditional_policy{relift_policy.beam_width, joint_policy.conditional_relift_depth,
                                          relift_policy.early_stopping};
    const auto expand_direction = [&](Basis conditioned_basis) {
        const auto conditioned = static_cast<std::size_t>(conditioned_basis);
        const auto target = 1 - conditioned;
        JointDirectionTrace direction{conditioned_basis, {}, {}};
        RankedPairs expanded = beam;
        for (const auto* hypothesis : choose_hypotheses(beam, conditioned, joint_policy.correlation_beam_width)) {
            auto context = priors->condition(conditioned_basis, *hypothesis);
            ++stats.contexts;
            stats.infeasible_contexts += !context.feasible;

            std::vector<Candidate> seeds;
            if (context.feasible) {
                seeds = initial[target];
                for (const auto* parent : beam) {
                    if (parent->first.sectors[conditioned] == context.conditioning_support) {
                        Candidate seed{};
                        seed.support = parent->first.sectors[target];
                        seeds.push_back(std::move(seed));
                    }
                }
            }

            auto generated = generate_conditional(model, std::move(context), sector_syndromes[target],
                                                  seeds, conditional_policy);
            stats.conditional_stage1_calls += generated.stage1_calls;
            stats.conditional_stage2_calls += generated.stage2_calls;
            stats.conditional_relift_iterations += generated.relift_iterations;
            stats.conditional_relift_calls += generated.relift.calls;
            stats.conditional_relift_cache_hits += generated.relift.cache_hits;

            JointExpansionTrace expansion;
            if (trace) {
                expansion.conditioning_support = generated.context.conditioning_support;
            }
            for (auto& candidate : generated.beam) {
                if (trace) {
                    expansion.target_supports.push_back(candidate.support);
                }
                PairSupports supports;
                supports.sectors[conditioned] = generated.context.conditioning_support;
                supports.sectors[target] = std::move(candidate.support);
                consider(expanded, std::move(supports));
            }
            if (trace) {
                direction.expansions.push_back(std::move(expansion));
            }
        }
        prune_pairs(expanded, relift_policy.beam_width);
        beam = std::move(expanded);
        if (trace) {
            direction.beam = beam_supports(beam);
            result.directions.push_back(std::move(direction));
        }
    };

    while (stats.correlation_sweeps < joint_policy.correlation_rounds) {
        const RankedPairs previous = relift_policy.early_stopping ? beam : RankedPairs{};
        expand_direction(Basis::X);
        expand_direction(Basis::Z);
        ++stats.correlation_sweeps;
        // Every retained support has the same seeds and scheduled contexts on
        // a repeat of an unchanged sweep. Cache entries keep pair identity stable.
        if (relift_policy.early_stopping && beam == previous &&
            stats.correlation_sweeps < joint_policy.correlation_rounds) {
            stats.early_stopped = true;
            break;
        }
    }

    result.beam.reserve(beam.size());
    for (auto* pair : beam) {
        result.beam.push_back({pair->first, std::move(pair->second)});
    }
    return result;
}

}  // namespace chromalift
