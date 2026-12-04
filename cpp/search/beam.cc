// SPDX-License-Identifier: Apache-2.0

#include "search/beam.h"

#include <algorithm>
#include <stdexcept>
#include <utility>

namespace chromalift {

std::vector<Candidate> top_beam(std::vector<Candidate> candidates, std::size_t width) {
    if (width == 0) {
        throw std::invalid_argument("Beam width must be positive");
    }

    // Group by canonical correction first so every duplicate competes for its representative.
    std::ranges::stable_sort(candidates, [](const Candidate& first, const Candidate& second) {
        if (first.support == second.support) {
            return better_candidate(first, second);
        }
        return first.support < second.support;
    });
    const auto duplicates = std::ranges::unique(candidates, {}, &Candidate::support);
    candidates.erase(duplicates.begin(), duplicates.end());
    std::ranges::sort(candidates, better_candidate);
    candidates.resize(std::min(candidates.size(), width));
    return candidates;
}

ReliftSearch search_relift(std::vector<Candidate> seeds, const ReliftPolicy& policy,
                           ReliftOperator& relift, bool capture_history) {
    ReliftSearch result{top_beam(std::move(seeds), policy.beam_width), 0, {}};
    if (result.beam.empty()) {
        return result;
    }
    if (capture_history) {
        result.minimum_history.push_back(result.beam.front().css_score);
    }

    for (std::size_t iteration = 0; iteration < policy.relift_depth; ++iteration) {
        std::vector<Candidate> candidates = result.beam;
        for (const auto& parent : result.beam) {
            for (std::size_t color = 0; color < 3; ++color) {
                if (auto child = relift.expand(parent, color, iteration + 1)) {
                    candidates.push_back(std::move(*child));
                }
            }
        }

        auto next = top_beam(std::move(candidates), policy.beam_width);
        const bool unchanged = policy.early_stopping &&
            std::ranges::equal(result.beam, next, {}, &Candidate::support, &Candidate::support);
        result.beam = std::move(next);
        ++result.iterations;
        if (capture_history) {
            result.minimum_history.push_back(result.beam.front().css_score);
        }
        if (unchanged) {
            break;
        }
    }
    return result;
}

}  // namespace chromalift
