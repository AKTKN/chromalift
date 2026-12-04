// SPDX-License-Identifier: Apache-2.0

#include "decoder/lee_shared.h"

#include <algorithm>
#include <cmath>
#include <set>
#include <stdexcept>

namespace chromalift {
namespace {

double lee_log_odds(double probability) {
    if (!(probability > 0.0 && probability < 0.5)) {
        throw std::invalid_argument("lee_shared requires representable positive CSS priors below 0.5");
    }
    return std::log((1.0 - probability) / probability);
}

struct CssSource {
    std::size_t sector;
    std::size_t id;
    double probability;
    std::vector<std::size_t> targets;
};

std::vector<CssSource> order_css_sources(const CompiledModel& model) {
    std::vector<CssSource> sources;
    for (std::size_t sector = 0; sector < model.projection.sectors.size(); ++sector) {
        const auto& projection = model.projection.sectors[sector];
        for (std::size_t id = 0; id < projection.variables.size(); ++id) {
            const auto& variable = projection.variables[id];
            const double probability = variable.prior.probability();
            if (!(probability > 0.0 && probability < 0.5)) {
                throw std::invalid_argument("lee_shared requires positive CSS priors below 0.5");
            }
            CssSource source{sector, id, probability, {}};
            for (auto detector : variable.detectors) {
                source.targets.push_back(projection.detector_ids[detector]);
            }
            for (auto observable : variable.observables) {
                source.targets.push_back(model.raw.detectors.size() + observable);
            }
            sources.push_back(std::move(source));
        }
    }
    // Lee's flattened CSS DEM uses Stim's lexicographic target order, with
    // detector targets ordered before observable targets.
    std::ranges::sort(sources, {}, &CssSource::targets);
    return sources;
}

struct LeeEdge {
    MatchingEdge endpoints;
    std::size_t sector;
    std::size_t id;
    double weight;
};

// Input edge IDs are also the reference column order for adjacency insertion.
class LeeGraph {
public:
    LeeGraph(std::size_t node_count, std::vector<LeeEdge> edges)
        : columns(std::move(edges)), matcher(make_matcher(node_count)) {}

    std::int64_t ticks(std::size_t edge) const {
        return static_cast<std::int64_t>(std::round(columns[edge].weight * matcher.weight_scale()));
    }

    const std::vector<LeeEdge> columns;
    MatchingEngine matcher;

private:
    MatchingEngine make_matcher(std::size_t node_count) const {
        std::vector<MatchingEdge> endpoints;
        std::vector<double> weights;
        endpoints.reserve(columns.size());
        weights.reserve(columns.size());
        for (const auto& edge : columns) {
            endpoints.push_back(edge.endpoints);
            weights.push_back(edge.weight);
        }
        return MatchingEngine(std::make_shared<const GraphTopology>(node_count, std::move(endpoints)), weights);
    }
};

struct RestrictionColumns {
    std::vector<LeeEdge> edges;
    std::array<std::vector<std::size_t>, 2> ids;
};

RestrictionColumns make_restriction(const CompiledModel& model, std::size_t color,
                                    std::span<const CssSource> sources) {
    RestrictionColumns columns;
    for (std::size_t sector = 0; sector < columns.ids.size(); ++sector) {
        columns.ids[sector].assign(model.colors[sector][color].stage1_sources.size(), kNoIndex);
    }
    std::vector<double> parity_products;
    for (const auto& source : sources) {
        const auto& decomposition = model.colors[source.sector][color];
        const auto local_id = decomposition.source_to_stage1[source.id];
        if (local_id == kNoIndex) {
            continue;
        }
        auto& id = columns.ids[source.sector][local_id];
        if (id == kNoIndex) {
            id = columns.edges.size();
            const auto& detector_ids = model.projection.sectors[source.sector].detector_ids;
            const auto raw_row = [&](std::size_t row) {
                return row == kBoundary ? kBoundary : detector_ids[decomposition.restriction_detector_ids[row]];
            };
            const auto [first, second] = decomposition.stage1_topology->edges()[local_id];
            columns.edges.push_back({{raw_row(first), raw_row(second)}, source.sector, local_id, 0.0});
            parity_products.push_back(1.0);
        }
        parity_products[id] *= 1.0 - 2.0 * source.probability;
    }
    for (std::size_t id = 0; id < columns.edges.size(); ++id) {
        columns.edges[id].weight = lee_log_odds((1.0 - parity_products[id]) / 2.0);
    }
    return columns;
}

std::vector<LeeEdge> make_lift(const CompiledModel& model, std::size_t color,
                              std::span<const CssSource> sources, const RestrictionColumns& restriction) {
    // Lee converts each singleton probability via the same product formula
    // as Stage 1 and reverses a stable ascending-probability column sort.
    std::vector<double> probabilities;
    std::vector<std::size_t> order;
    probabilities.reserve(sources.size());
    order.reserve(sources.size());
    for (const auto& source : sources) {
        probabilities.push_back((1.0 - (1.0 - 2.0 * source.probability)) / 2.0);
        order.push_back(sources.size() - 1 - order.size());
    }
    std::stable_sort(order.begin(), order.end(), [&](auto first, auto second) {
        return probabilities[first] > probabilities[second];
    });

    std::vector<LeeEdge> columns;
    std::set<std::pair<std::size_t, std::size_t>> seen;
    const auto physical_rows = model.raw.detectors.size();
    for (const auto index : order) {
        const auto& source = sources[index];
        const auto& decomposition = model.colors[source.sector][color];
        const auto edge = decomposition.source_to_stage2[source.id];
        if (edge == kNoIndex) {
            continue;
        }
        const auto& detector_ids = model.projection.sectors[source.sector].detector_ids;
        const auto lift_rows = decomposition.lift_detector_ids.size();
        const auto full_row = [&](std::size_t row) {
            if (row == kBoundary) {
                return kBoundary;
            }
            if (row < lift_rows) {
                return detector_ids[decomposition.lift_detector_ids[row]];
            }
            return physical_rows + restriction.ids[source.sector][row - lift_rows];
        };
        const auto& endpoints = decomposition.stage2_topology->edges()[edge];
        const auto first = full_row(endpoints.first);
        const auto second = full_row(endpoints.second);
        const auto [low, high] = std::minmax(first, second);
        // The check-matrix constructor ignores empty columns and keeps the
        // first minimum unrounded cost for each parallel endpoint pair.
        if (low != kBoundary && seen.emplace(low, high).second) {
            columns.push_back({{low, high}, source.sector, source.id, lee_log_odds(probabilities[index])});
        }
    }
    return columns;
}

struct ColorMatch {
    MatchingResult restriction{false, {}, 0, 0.0};
    std::optional<MatchingResult> lift;
};

class ColorWorkspace {
public:
    ColorWorkspace(const CompiledModel& model, std::size_t color, std::span<const CssSource> sources)
        : ColorWorkspace(model, color, sources, make_restriction(model, color, sources)) {}

    ColorMatch solve(std::span<const std::uint8_t> syndrome) {
        restriction_odd_.clear();
        lift_odd_.clear();
        for (std::size_t row = 0; row < syndrome.size(); ++row) {
            if (syndrome[row]) {
                auto& odd = model_.raw.detectors[row].color == color_ ? lift_odd_ : restriction_odd_;
                odd.push_back(row);
            }
        }
        ColorMatch result;
        result.restriction = stage1.matcher.solve(restriction_odd_);
        if (result.restriction.feasible) {
            for (auto edge : result.restriction.edge_ids) {
                lift_odd_.push_back(syndrome.size() + edge);
            }
            result.lift = stage2.matcher.solve(lift_odd_);
        }
        return result;
    }

    LeeGraph stage1;
    LeeGraph stage2;

private:
    ColorWorkspace(const CompiledModel& model, std::size_t color, std::span<const CssSource> sources,
                   RestrictionColumns restriction)
        : stage1(model.raw.detectors.size(), std::move(restriction.edges)),
          stage2(model.raw.detectors.size() + stage1.columns.size(), make_lift(model, color, sources, restriction)),
          model_(model), color_(color) {}

    const CompiledModel& model_;
    std::size_t color_;
    std::vector<std::size_t> restriction_odd_;
    std::vector<std::size_t> lift_odd_;
};

}  // namespace

std::optional<std::size_t> select_lee_shared_color(const std::array<std::optional<double>, 3>& weights) {
    std::optional<std::size_t> best;
    for (std::size_t color = 0; color < weights.size(); ++color) {
        if (weights[color] && (!best || *weights[color] < *weights[*best])) {
            best = color;
        }
    }
    return best;
}

struct LeeSharedDecoder::Impl {
    Impl(const CompiledModel& model, const std::vector<CssSource>& sources)
        : model_(model), colors_{ColorWorkspace(model, 0, sources), ColorWorkspace(model, 1, sources),
                                 ColorWorkspace(model, 2, sources)},
          parity_(model.raw.observable_bases.size()) {
        for (std::size_t sector = 0; sector < css_weights_.size(); ++sector) {
            const auto& variables = model_.projection.sectors[sector].variables;
            auto& weights = css_weights_[sector];
            weights.reserve(variables.size());
            for (const auto& variable : variables) {
                weights.push_back(variable.prior.log_odds());
            }
        }
    }

    std::array<Candidate, 2> score(std::size_t color, const MatchingResult& match,
                                   std::span<const std::uint8_t> syndrome, bool trace) {
        std::array<Candidate, 2> candidates{};
        for (auto& candidate : candidates) {
            candidate.color = color;
        }
        const auto& lift = colors_[color].stage2;
        for (const auto edge : match.edge_ids) {
            const auto& column = lift.columns[edge];
            auto& candidate = candidates[column.sector];
            candidate.support.push_back(column.id);
            if (trace) {
                candidate.lift_weight += lift.ticks(edge);
            }
        }

        residual_.assign(syndrome.begin(), syndrome.end());
        std::ranges::fill(parity_, 0);
        for (std::size_t sector = 0; sector < candidates.size(); ++sector) {
            const auto& projection = model_.projection.sectors[sector];
            auto& candidate = candidates[sector];
            std::ranges::sort(candidate.support);
            for (auto source : candidate.support) {
                const auto& variable = projection.variables[source];
                candidate.css_score += css_weights_[sector][source];
                for (auto detector : variable.detectors) {
                    residual_[projection.detector_ids[detector]] ^= 1;
                }
                for (auto observable : variable.observables) {
                    parity_[observable] ^= 1;
                }
            }
            for (auto observable : projection.observable_ids) {
                if (parity_[observable]) {
                    candidate.observables.push_back(observable);
                }
            }
        }
        if (std::ranges::any_of(residual_, [](auto value) { return value != 0; })) {
            throw std::logic_error("lee_shared Stage 2 correction does not reproduce the full detector syndrome");
        }
        return candidates;
    }

    void trace_attempt(LeeSharedSelection& result, std::size_t color, const ColorMatch& match,
                       std::array<Candidate, 2> candidates) const {
        std::array<ColorAttempt, 2> attempts;
        const auto& restriction = colors_[color].stage1;
        for (auto edge : match.restriction.edge_ids) {
            const auto& column = restriction.columns[edge];
            auto& attempt = attempts[column.sector];
            attempt.restriction_edges.push_back(column.id);
            attempt.restriction_weight += restriction.ticks(edge);
        }
        for (std::size_t sector = 0; sector < attempts.size(); ++sector) {
            const auto& projection = model_.projection.sectors[sector];
            if (projection.detector_ids.empty() && projection.variables.empty()) {
                continue;
            }
            auto& attempt = attempts[sector];
            attempt.color = color;
            attempt.restriction_feasible = match.restriction.feasible;
            attempt.lift_called = match.lift.has_value();
            std::ranges::sort(attempt.restriction_edges);
            if (match.lift && match.lift->feasible) {
                attempt.candidate = std::move(candidates[sector]);
            }
            result.attempts[sector].push_back(std::move(attempt));
        }
    }

    LeeSharedSelection decode(std::span<const std::uint8_t> syndrome, bool trace) {
        LeeSharedSelection result;
        std::array<ColorMatch, 3> matches;
        for (std::size_t color = 0; color < colors_.size(); ++color) {
            auto& workspace = colors_[color];
            auto& match = matches[color];
            match = workspace.solve(syndrome);
            const double lift_scale = workspace.stage2.matcher.weight_scale();
            result.stage2_calls += match.lift.has_value();
            if (match.lift && match.lift->feasible) {
                // MatchingEngine reports undoubled ticks. PyMatching divides
                // the doubled objective by twice the full graph scale.
                result.weights[color] = static_cast<double>(match.lift->quantized_weight) / lift_scale;
            }
            if (trace) {
                result.stage1_scales[color] = workspace.stage1.matcher.weight_scale();
                result.stage2_scales[color] = lift_scale;
            }
        }
        result.color = select_lee_shared_color(result.weights);
        if (trace) {
            for (std::size_t color = 0; color < colors_.size(); ++color) {
                const auto& match = matches[color];
                auto candidates = result.weights[color] ? score(color, *match.lift, syndrome, true)
                                                        : std::array<Candidate, 2>{};
                if (color == result.color) {
                    result.selected = candidates;
                }
                trace_attempt(result, color, match, std::move(candidates));
            }
        } else if (result.color) {
            const auto color = *result.color;
            result.selected = score(color, *matches[color].lift, syndrome, false);
        }
        return result;
    }

    const CompiledModel& model_;
    std::array<ColorWorkspace, 3> colors_;
    std::array<std::vector<double>, 2> css_weights_;
    std::vector<std::uint8_t> residual_;
    std::vector<std::uint8_t> parity_;
};

LeeSharedDecoder::LeeSharedDecoder(const CompiledModel& model)
    : impl_(std::make_unique<Impl>(model, order_css_sources(model))) {}

LeeSharedDecoder::~LeeSharedDecoder() = default;

LeeSharedSelection LeeSharedDecoder::decode(std::span<const std::uint8_t> syndrome, bool trace) {
    return impl_->decode(syndrome, trace);
}

std::pair<std::size_t, std::size_t> LeeSharedDecoder::workspace_builds() const {
    std::pair<std::size_t, std::size_t> counts{};
    for (const auto& color : impl_->colors_) {
        counts.first += color.stage1.matcher.workspace_builds();
        counts.second += color.stage2.matcher.workspace_builds();
    }
    return counts;
}

}  // namespace chromalift
