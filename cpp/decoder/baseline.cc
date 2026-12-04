// SPDX-License-Identifier: Apache-2.0

#include "decoder/baseline.h"

#include <algorithm>
#include <functional>
#include <limits>
#include <stdexcept>
#include <tuple>
#include <utility>

#include "matching/prior_matching.h"

namespace chromalift {
namespace {

PriorMatcher make_lift_matcher(const SectorProjection& sector, const ColorDecomposition& color) {
    std::vector<ParityPrior> priors;
    priors.reserve(color.stage2_to_source.size());
    for (const auto source : color.stage2_to_source) {
        priors.push_back(sector.variables.at(source).prior);
    }
    return PriorMatcher(color.stage2_topology, priors);
}

bool excludes_fixed_source(const SectorProjection& sector, const ColorDecomposition& color) {
    for (std::size_t source = 0; source < sector.variables.size(); ++source) {
        const auto& prior = sector.variables[source].prior;
        if (prior.minority == 0 && prior.inverted && color.source_to_stage2.at(source) == kNoIndex) {
            return true;
        }
    }
    return false;
}

struct ColorWorkspace {
    ColorWorkspace(const SectorProjection& sector, const ColorDecomposition& color)
        : model(color), restriction(color.stage1_topology, color.stage1_priors),
          lift(make_lift_matcher(sector, color)), excludes_fixed(excludes_fixed_source(sector, color)) {
        const auto detector_count = sector.detector_ids.size();
        const auto valid_detector = [detector_count](std::size_t row) { return row < detector_count; };
        if (color.stage1_topology->num_nodes() != color.restriction_detector_ids.size() ||
            color.stage2_topology->num_nodes() != color.lift_detector_ids.size() + color.stage1_priors.size() ||
            !std::ranges::all_of(color.restriction_detector_ids, valid_detector) ||
            !std::ranges::all_of(color.lift_detector_ids, valid_detector)) {
            throw std::invalid_argument("Color row maps must match the sector syndrome and stage graphs");
        }
    }

    const ColorDecomposition& model;
    PriorMatcher restriction;
    PriorMatcher lift;
    bool excludes_fixed;
};

void sort_xor(std::vector<std::size_t>& indices) {
    std::ranges::sort(indices);
    std::size_t kept = 0;
    for (std::size_t first = 0; first < indices.size();) {
        std::size_t end = first + 1;
        while (end < indices.size() && indices[end] == indices[first]) {
            ++end;
        }
        if ((end - first) % 2 != 0) {
            indices[kept++] = indices[first];
        }
        first = end;
    }
    indices.resize(kept);
}

}  // namespace

bool better_candidate(const Candidate& first, const Candidate& second) {
    return std::tie(first.css_score, first.support, first.color) <
           std::tie(second.css_score, second.support, second.color);
}

struct SectorDecoder::Impl {
    Impl(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors)
        : sector_(sector), colors_{ColorWorkspace(sector, colors[0]), ColorWorkspace(sector, colors[1]),
                                    ColorWorkspace(sector, colors[2])},
          restriction_residual_(sector.detector_ids.size()) {
        for (std::size_t color = 0; color < colors_.size(); ++color) {
            if (colors_[color].model.color != color) {
                throw std::invalid_argument("Expected color decompositions in red, green, blue order");
            }
        }
        css_weights_.reserve(sector.variables.size());
        for (std::size_t source = 0; source < sector.variables.size(); ++source) {
            const auto weight = sector.variables[source].prior.log_odds();
            if (weight == -std::numeric_limits<double>::infinity()) {
                fixed_ones_.push_back(source);
                css_weights_.push_back(0.0);
            } else {
                css_weights_.push_back(weight);
            }
        }
    }

    ColorWorkspace& validate_input(std::size_t color, std::span<const std::uint8_t> syndrome) {
        if (color >= colors_.size()) {
            throw std::invalid_argument("Color must be red, green or blue (0..2)");
        }
        if (syndrome.size() != sector_.detector_ids.size() || std::ranges::any_of(syndrome, [](auto bit) {
                return bit > 1;
            })) {
            throw std::invalid_argument("Expected a binary syndrome in sector detector order");
        }
        return colors_[color];
    }

    void set_odd_rows(std::span<const std::uint8_t> syndrome, std::span<const std::size_t> detector_ids) {
        odd_rows_.clear();
        for (std::size_t row = 0; row < detector_ids.size(); ++row) {
            if (syndrome[detector_ids[row]] != 0) {
                odd_rows_.push_back(row);
            }
        }
    }

    Candidate reconstruct(const ColorDecomposition& color, std::span<const std::uint8_t> syndrome,
                          const MatchingResult& match) {
        Candidate candidate{{}, {}, 0.0, color.color, match.quantized_weight};
        candidate.support.reserve(match.edge_ids.size());
        for (const auto id : match.edge_ids) {
            candidate.support.push_back(color.stage2_to_source.at(id));
        }
        std::ranges::sort(candidate.support);
        if (std::ranges::adjacent_find(candidate.support) != candidate.support.end()) {
            throw std::logic_error("Stage 2 produced repeated CSS sources");
        }
        for (const auto source : fixed_ones_) {
            if (!std::ranges::binary_search(candidate.support, source)) {
                throw std::logic_error("Stage 2 omitted a fixed CSS source");
            }
        }

        verification_residual_.assign(syndrome.begin(), syndrome.end());
        for (const auto source : candidate.support) {
            const auto& variable = sector_.variables.at(source);
            const double weight = css_weights_.at(source);
            if (weight == std::numeric_limits<double>::infinity()) {
                throw std::logic_error("Stage 2 selected an impossible CSS source");
            }
            candidate.css_score += weight;
            for (const auto detector : variable.detectors) {
                verification_residual_.at(detector) ^= 1;
            }
            candidate.observables.insert(candidate.observables.end(),
                                         variable.observables.begin(), variable.observables.end());
        }
        if (std::ranges::any_of(verification_residual_, [](auto bit) { return bit != 0; })) {
            throw std::logic_error("Stage 2 correction does not reproduce the full sector syndrome");
        }
        sort_xor(candidate.observables);
        return candidate;
    }

    std::optional<Candidate> solve_lift(ColorWorkspace& work, std::span<const std::uint8_t> syndrome,
                                        std::span<const std::size_t> restriction_edges) {
        if (work.excludes_fixed) {
            return std::nullopt;
        }
        const auto& color = work.model;
        set_odd_rows(syndrome, color.lift_detector_ids);
        const auto virtual_start = color.lift_detector_ids.size();
        for (const auto edge : restriction_edges) {
            odd_rows_.push_back(virtual_start + edge);
        }
        const auto match = work.lift.solve(odd_rows_);
        if (!match.feasible) {
            return std::nullopt;
        }
        return reconstruct(color, syndrome, match);
    }

    ColorAttempt generate(std::size_t color, std::span<const std::uint8_t> syndrome) {
        auto& work = validate_input(color, syndrome);
        set_odd_rows(syndrome, work.model.restriction_detector_ids);
        auto match = work.restriction.solve(odd_rows_);
        if (!match.feasible) {
            return {};
        }
        auto candidate = solve_lift(work, syndrome, match.edge_ids);
        return {true, std::move(match.edge_ids), std::move(candidate)};
    }

    std::optional<Candidate> lift(std::size_t color, std::span<const std::uint8_t> syndrome,
                                  std::span<const std::size_t> restriction_edges) {
        auto& work = validate_input(color, syndrome);
        const auto& model = work.model;
        const auto& edges = model.stage1_topology->edges();
        if ((!restriction_edges.empty() && restriction_edges.back() >= edges.size()) ||
            std::adjacent_find(restriction_edges.begin(), restriction_edges.end(), std::greater_equal<>()) !=
                restriction_edges.end()) {
            throw std::invalid_argument("Expected sorted unique Stage 1 edge IDs in range");
        }
        const auto& rows = model.restriction_detector_ids;
        for (std::size_t row = 0; row < rows.size(); ++row) {
            restriction_residual_[row] = syndrome[rows[row]];
        }
        for (const auto edge : restriction_edges) {
            const auto [first, second] = edges[edge];
            if (first != kBoundary) {
                restriction_residual_[first] ^= 1;
            }
            if (second != kBoundary) {
                restriction_residual_[second] ^= 1;
            }
        }
        if (std::ranges::any_of(std::span(restriction_residual_).first(rows.size()), [](auto bit) {
                return bit != 0;
            })) {
            return std::nullopt;
        }
        return solve_lift(work, syndrome, restriction_edges);
    }

    const SectorProjection& sector_;
    std::array<ColorWorkspace, 3> colors_;
    std::vector<double> css_weights_;
    std::vector<std::size_t> fixed_ones_;
    std::vector<std::size_t> odd_rows_;
    std::vector<std::uint8_t> restriction_residual_;
    std::vector<std::uint8_t> verification_residual_;
};

SectorDecoder::SectorDecoder(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors)
    : impl_(std::make_unique<Impl>(sector, colors)) {}

SectorDecoder::~SectorDecoder() = default;

ColorAttempt SectorDecoder::generate(std::size_t color, std::span<const std::uint8_t> syndrome) {
    return impl_->generate(color, syndrome);
}

std::optional<Candidate> SectorDecoder::lift(std::size_t color, std::span<const std::uint8_t> syndrome,
                                             std::span<const std::size_t> restriction_edges) {
    return impl_->lift(color, syndrome, restriction_edges);
}

}  // namespace chromalift
