// SPDX-License-Identifier: Apache-2.0

#include "search/relift.h"

#include <algorithm>
#include <functional>
#include <stdexcept>
#include <utility>

namespace chromalift {
namespace {

void validate_support(std::span<const std::size_t> support, std::size_t limit, const char* message) {
    if ((!support.empty() && support.back() >= limit) ||
        std::adjacent_find(support.begin(), support.end(), std::greater_equal<>()) != support.end()) {
        throw std::invalid_argument(message);
    }
}

void reduce_parity(std::vector<std::size_t>& edges) {
    std::ranges::sort(edges);
    std::size_t kept = 0;
    for (std::size_t first = 0; first < edges.size();) {
        auto end = first + 1;
        while (end < edges.size() && edges[end] == edges[first]) {
            ++end;
        }
        if ((end - first) % 2 != 0) {
            edges[kept++] = edges[first];
        }
        first = end;
    }
    edges.resize(kept);
}

}  // namespace

std::optional<std::vector<std::size_t>> project_for_relift(
    std::span<const std::size_t> support, const ColorDecomposition& color) {
    const auto source_count = color.source_to_stage2.size();
    if (color.source_to_stage1.size() != source_count) {
        throw std::invalid_argument("Relift Stage 1 and Stage 2 source maps must have equal size");
    }
    validate_support(support, source_count, "Expected sorted unique CSS source IDs in range for relift");
    std::vector<std::size_t> projected;
    projected.reserve(support.size());
    for (const auto source : support) {
        if (color.source_to_stage2[source] == kNoIndex) {
            return std::nullopt;
        }
        const auto edge = color.source_to_stage1[source];
        if (edge != kNoIndex) {
            projected.push_back(edge);
        }
    }
    reduce_parity(projected);
    return projected;
}

ReliftOperator::ReliftOperator(SectorDecoder& decoder, const std::array<ColorDecomposition, 3>& colors,
                               std::span<const std::uint8_t> syndrome)
    : decoder_(decoder), colors_(colors), syndrome_(syndrome.begin(), syndrome.end()) {
    const auto& first = colors_.front();
    if (syndrome_.size() != first.restriction_detector_ids.size() + first.lift_detector_ids.size() ||
        std::ranges::any_of(syndrome_, [](auto bit) { return bit > 1; })) {
        throw std::invalid_argument("Expected a binary relift syndrome in sector detector order");
    }
}

void ReliftOperator::remember(std::span<const ColorAttempt> initial) {
    for (const auto& attempt : initial) {
        if (!attempt.lift_called) {
            continue;
        }
        if (attempt.color >= cache_.size() ||
            (attempt.candidate && attempt.candidate->color != attempt.color)) {
            throw std::invalid_argument("Relift cache seed must have a matching red, green or blue color");
        }
        validate_support(attempt.restriction_edges, colors_[attempt.color].stage1_priors.size(),
                         "Expected sorted unique Stage 1 edge IDs in range for relift cache seed");
        const auto [entry, inserted] = cache_[attempt.color].try_emplace(
            attempt.restriction_edges, attempt.candidate);
        if (inserted && entry->second) {
            entry->second->member = 0;
            entry->second->relift_depth = 0;
        }
    }
}

std::optional<Candidate> ReliftOperator::expand(const Candidate& parent, std::size_t color, std::size_t layer) {
    if (color >= cache_.size()) {
        throw std::invalid_argument("Relift color must be red, green or blue (0..2)");
    }
    auto projected = project_for_relift(parent.support, colors_[color]);
    if (!projected) {
        ++stats_.incompatible;
        return std::nullopt;
    }

    auto& cache = cache_[color];
    auto entry = cache.find(*projected);
    if (entry != cache.end()) {
        ++stats_.cache_hits;
    } else {
        ++stats_.calls;
        auto candidate = decoder_.lift(color, syndrome_, *projected);
        entry = cache.emplace(std::move(*projected), std::move(candidate)).first;
    }
    auto result = entry->second;
    if (result) {
        result->color = color;
        result->member = parent.member;
        result->relift_depth = layer;
    }
    return result;
}

}  // namespace chromalift
