// SPDX-License-Identifier: Apache-2.0

#include "scoring/joint_scorer.h"

#include <algorithm>
#include <functional>
#include <limits>
#include <stdexcept>
#include <utility>

#include "matching/prior_matching.h"

namespace chromalift {
namespace {

bool canonical_support(std::span<const std::size_t> support, std::size_t width) {
    return (support.empty() || support.back() < width) &&
           std::adjacent_find(support.begin(), support.end(), std::greater_equal<>()) == support.end();
}

bool any_odd(std::span<const std::uint8_t> parity) {
    return std::ranges::any_of(parity, [](auto bit) { return bit != 0; });
}

void reduce_parity(std::vector<std::size_t>& indices) {
    std::ranges::sort(indices);
    std::size_t kept = 0;
    for (std::size_t first = 0; first < indices.size();) {
        auto end = first + 1;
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

PriorMatcher make_matcher(const CompiledModel& model) {
    const auto& x = model.projection.sectors[0];
    const auto& z = model.projection.sectors[1];
    std::vector<MatchingEdge> edges;
    std::vector<ParityPrior> priors;
    const auto count = model.raw.faults.size();
    edges.reserve(count);
    priors.reserve(count);
    for (std::size_t raw = 0; raw < count; ++raw) {
        const auto i = x.raw_to_variable.at(raw);
        const auto j = z.raw_to_variable.at(raw);
        edges.push_back({i == kNoIndex ? kBoundary : i,
                         j == kNoIndex ? kBoundary : x.variables.size() + j});
        priors.push_back(ParityPrior::from_probability(model.raw.faults[raw].probability));
    }
    const auto topology = std::make_shared<GraphTopology>(
        x.variables.size() + z.variables.size(), std::move(edges));
    return PriorMatcher(topology, priors);
}

}  // namespace

struct JointScorer::Impl {
    explicit Impl(const CompiledModel& model)
        : model_(model), matcher_(make_matcher(model)),
          observable_residual_(model.raw.observable_bases.size()) {
        const auto& faults = model.raw.faults;
        original_weights_.reserve(faults.size());
        for (std::size_t raw = 0; raw < faults.size(); ++raw) {
            const auto prior = ParityPrior::from_probability(faults[raw].probability);
            if (prior.minority == 0 && prior.inverted) {
                fixed_ones_.push_back(raw);
                // A required variable has unit probability in the normalized objective.
                original_weights_.push_back(0.0);
            } else {
                original_weights_.push_back(prior.log_odds());
            }
        }
    }

    void add_css_component(const SectorProjection& sector, std::span<const std::size_t> support,
                           std::size_t offset) {
        for (const auto source : support) {
            requested_nodes_.push_back(offset + source);
            const auto& variable = sector.variables[source];
            for (const auto row : variable.detectors) {
                detector_residual_[sector.detector_ids[row]] ^= 1;
            }
            for (const auto observable : variable.observables) {
                observable_residual_[observable] ^= 1;
            }
        }
    }

    void set_request(std::span<const std::size_t> x, std::span<const std::size_t> z,
                     std::span<const std::uint8_t> raw_syndrome) {
        const auto& x_sector = model_.projection.sectors[0];
        const auto& z_sector = model_.projection.sectors[1];
        if (!canonical_support(x, x_sector.variables.size()) ||
            !canonical_support(z, z_sector.variables.size())) {
            throw std::invalid_argument("Expected sorted unique X and Z CSS source IDs in range");
        }
        if (raw_syndrome.size() != model_.raw.detectors.size() ||
            std::ranges::any_of(raw_syndrome, [](auto bit) { return bit > 1; })) {
            throw std::invalid_argument("Expected a binary syndrome in raw detector order");
        }

        requested_nodes_.clear();
        detector_residual_.assign(raw_syndrome.begin(), raw_syndrome.end());
        std::ranges::fill(observable_residual_, 0);
        add_css_component(x_sector, x, 0);
        add_css_component(z_sector, z, x_sector.variables.size());
        if (any_odd(detector_residual_)) {
            throw std::invalid_argument("CSS pair does not reproduce the supplied raw syndrome");
        }
    }

    JointScore reconstruct(MatchingResult match, std::span<const std::uint8_t> raw_syndrome) {
        if (!canonical_support(match.edge_ids, model_.raw.faults.size()) ||
            !std::ranges::includes(match.edge_ids, fixed_ones_)) {
            throw std::logic_error(
                "Joint reconstruction produced invalid raw source IDs or omitted a fixed fault");
        }
        const auto& x = model_.projection.sectors[0];
        const auto& z = model_.projection.sectors[1];
        JointScore result{true, std::move(match.edge_ids), {}, 0.0, match.quantized_weight};
        for (std::size_t observable = 0; observable < observable_residual_.size(); ++observable) {
            if (observable_residual_[observable]) {
                result.observables.push_back(observable);
            }
        }

        reconstructed_nodes_.clear();
        detector_residual_.assign(raw_syndrome.begin(), raw_syndrome.end());
        for (const auto raw : result.raw_support) {
            const auto& fault = model_.raw.faults[raw];
            const auto weight = original_weights_[raw];
            if (weight == std::numeric_limits<double>::infinity()) {
                throw std::logic_error("Joint reconstruction selected an impossible raw fault");
            }
            result.score += weight;
            const auto i = x.raw_to_variable[raw];
            const auto j = z.raw_to_variable[raw];
            if (i != kNoIndex) {
                reconstructed_nodes_.push_back(i);
            }
            if (j != kNoIndex) {
                reconstructed_nodes_.push_back(x.variables.size() + j);
            }
            for (const auto row : fault.detectors) {
                detector_residual_[row] ^= 1;
            }
            for (const auto observable : fault.observables) {
                observable_residual_[observable] ^= 1;
            }
        }
        reduce_parity(reconstructed_nodes_);
        if (reconstructed_nodes_ != requested_nodes_ || any_odd(detector_residual_) ||
            any_odd(observable_residual_)) {
            throw std::logic_error("Joint reconstruction disagrees with CSS, detector or observable parity");
        }
        return result;
    }

    JointScore score(std::span<const std::size_t> x, std::span<const std::size_t> z,
                     std::span<const std::uint8_t> raw_syndrome) {
        set_request(x, z, raw_syndrome);
        auto match = matcher_.solve(requested_nodes_);
        if (!match.feasible) {
            return {};
        }
        return reconstruct(std::move(match), raw_syndrome);
    }

    const CompiledModel& model_;
    PriorMatcher matcher_;
    std::vector<double> original_weights_;
    std::vector<std::size_t> fixed_ones_;
    std::vector<std::size_t> requested_nodes_;
    std::vector<std::size_t> reconstructed_nodes_;
    std::vector<std::uint8_t> detector_residual_;
    std::vector<std::uint8_t> observable_residual_;
};

JointScorer::JointScorer(const CompiledModel& model) : impl_(std::make_unique<Impl>(model)) {}

JointScorer::~JointScorer() = default;

JointScore JointScorer::score(std::span<const std::size_t> x, std::span<const std::size_t> z,
                              std::span<const std::uint8_t> raw_syndrome) {
    return impl_->score(x, z, raw_syndrome);
}

double JointScorer::weight_scale() const {
    return impl_->matcher_.weight_scale();
}

std::size_t JointScorer::workspace_builds() const {
    return impl_->matcher_.workspace_builds();
}

}  // namespace chromalift
