// SPDX-License-Identifier: Apache-2.0

#include "projection.h"

#include <algorithm>
#include <cmath>
#include <functional>
#include <map>
#include <span>
#include <stdexcept>
#include <utility>

namespace chromalift {
namespace {

std::size_t basis_index(Basis basis) {
    switch (basis) {
        case Basis::X:
            return 0;
        case Basis::Z:
            return 1;
    }
    throw std::invalid_argument("CSS basis must be X or Z");
}

std::size_t basis_color_code(std::span<const double> coordinates) {
    if (coordinates.size() < 4 || !std::ranges::all_of(coordinates, [](double value) {
            return std::isfinite(value);
        })) {
        throw std::invalid_argument("Expected at least four finite detector coordinates");
    }
    const double code = coordinates[3];
    if (code < 0 || code > 5 || std::trunc(code) != code) {
        throw std::invalid_argument("Expected an integer detector basis/color coordinate in 0..5");
    }
    return static_cast<std::size_t>(code);
}

void validate_probability(double probability) {
    if (!(probability >= 0 && probability <= 1)) {
        throw std::invalid_argument("Raw fault probability must be finite and in [0, 1]");
    }
}

void validate_minority(double minority) {
    if (!(minority >= 0 && minority <= 0.5)) {
        throw std::invalid_argument("Parity prior minority probability must be finite and in [0, 0.5]");
    }
}

void validate_targets(std::span<const std::size_t> targets, std::size_t count, const char* kind) {
    if (std::ranges::any_of(targets, [count](std::size_t id) { return id >= count; })) {
        throw std::invalid_argument(std::string("Raw fault ") + kind + " target out of range");
    }
}

void validate_canonical_targets(std::span<const std::size_t> targets, std::size_t count,
                                const char* kind) {
    validate_targets(targets, count, kind);
    if (std::adjacent_find(targets.begin(), targets.end(), std::greater_equal<>()) != targets.end()) {
        throw std::invalid_argument(std::string("Raw fault ") + kind + " targets must be sorted and unique");
    }
}

void canonicalize_targets(std::vector<std::size_t>& targets) {
    std::ranges::sort(targets);
    std::size_t kept = 0;
    for (std::size_t first = 0; first < targets.size();) {
        std::size_t end = first + 1;
        while (end < targets.size() && targets[end] == targets[first]) {
            ++end;
        }
        if ((end - first) % 2 != 0) {
            targets[kept++] = targets[first];
        }
        first = end;
    }
    targets.resize(kept);
}

using Effect = std::pair<std::vector<std::size_t>, std::vector<std::size_t>>;

void verify_projection(const GlobalDem& dem, const CssProjection& projection) {
    // Reconstruct Q from its independent reverse lists and check that a column
    // references at most one variable per sector.
    std::vector<std::size_t> reverse(dem.faults.size());
    for (const auto& sector : projection.sectors) {
        std::ranges::fill(reverse, kNoIndex);
        for (std::size_t variable = 0; variable < sector.variables.size(); ++variable) {
            for (const auto raw : sector.variables[variable].raw_fault_ids) {
                if (raw >= reverse.size() || reverse[raw] != kNoIndex) {
                    throw std::logic_error("CSS projection has invalid or repeated reverse fault IDs");
                }
                reverse[raw] = variable;
            }
        }
        if (reverse != sector.raw_to_variable) {
            throw std::logic_error("CSS projection fault maps disagree");
        }
    }

    // Recover each raw column via the projected supports in original row order.
    std::vector<std::size_t> detections;
    std::vector<std::size_t> observables;
    for (std::size_t raw = 0; raw < dem.faults.size(); ++raw) {
        detections.clear();
        observables.clear();
        for (const auto& sector : projection.sectors) {
            const auto variable = sector.raw_to_variable[raw];
            if (variable == kNoIndex) {
                continue;
            }
            const auto& effect = sector.variables.at(variable);
            for (const auto local : effect.detectors) {
                detections.push_back(sector.detector_ids.at(local));
            }
            observables.insert(observables.end(), effect.observables.begin(), effect.observables.end());
        }
        std::ranges::sort(detections);
        std::ranges::sort(observables);
        if (detections != dem.faults[raw].detectors || observables != dem.faults[raw].observables) {
            throw std::logic_error("CSS projection does not reproduce raw detector and observable support");
        }
    }
}

}  // namespace

GlobalDem make_global_dem(std::vector<std::vector<double>> coordinates,
                          std::vector<Basis> observable_bases, std::vector<RawFault> faults) {
    std::vector<DetectorMetadata> detectors;
    detectors.reserve(coordinates.size());
    for (auto& values : coordinates) {
        const auto code = basis_color_code(values);
        detectors.push_back({std::move(values), code < 3 ? Basis::X : Basis::Z, code % 3});
    }
    for (const auto basis : observable_bases) {
        basis_index(basis);
    }
    for (auto& fault : faults) {
        validate_probability(fault.probability);
        validate_targets(fault.detectors, detectors.size(), "detector");
        validate_targets(fault.observables, observable_bases.size(), "observable");
        canonicalize_targets(fault.detectors);
        canonicalize_targets(fault.observables);
    }
    return {std::move(detectors), std::move(observable_bases), std::move(faults)};
}

ParityPrior ParityPrior::from_probability(double probability) {
    validate_probability(probability);
    if (probability > 0.5) {
        return {1.0 - probability, true};
    }
    return {probability, false};
}

void ParityPrior::add(ParityPrior other) {
    validate_minority(minority);
    validate_minority(other.minority);
    // XOR the biases separately so rare deviations from an almost-certain
    // parity remain representable even when its displayed probability is one.
    minority = std::fma(1.0 - 2.0 * minority, other.minority, minority);
    inverted = minority < 0.5 && inverted != other.inverted;
}

double ParityPrior::probability() const {
    validate_minority(minority);
    return inverted ? 1.0 - minority : minority;
}

double ParityPrior::log_odds() const {
    validate_minority(minority);
    double magnitude = std::numeric_limits<double>::infinity();
    if (minority >= 0.25) {
        magnitude = std::log1p((1.0 - 2.0 * minority) / minority);
    } else if (minority > 0.0) {
        magnitude = std::log1p(-minority) - std::log(minority);
    }
    return inverted ? -magnitude : magnitude;
}

CssProjection project_css(const GlobalDem& dem) {
    CssProjection projection{};
    projection.sectors[0].basis = Basis::X;
    projection.sectors[1].basis = Basis::Z;
    for (auto& sector : projection.sectors) {
        sector.raw_to_variable.assign(dem.faults.size(), kNoIndex);
    }
    std::vector<std::size_t> detector_rows(dem.detectors.size());
    for (std::size_t id = 0; id < dem.detectors.size(); ++id) {
        const auto& detector = dem.detectors[id];
        const auto sector = basis_index(detector.basis);
        const auto code = basis_color_code(detector.coordinates);
        if (sector != code / 3 || detector.color != code % 3) {
            throw std::invalid_argument("Detector basis or color disagrees with its annotation");
        }
        auto& ids = projection.sectors[sector].detector_ids;
        detector_rows[id] = ids.size();
        ids.push_back(id);
    }
    for (std::size_t id = 0; id < dem.observable_bases.size(); ++id) {
        const auto sector = basis_index(dem.observable_bases[id]);
        projection.sectors[sector].observable_ids.push_back(id);
    }

    std::array<std::map<Effect, std::size_t>, 2> variables_by_effect;
    for (std::size_t raw = 0; raw < dem.faults.size(); ++raw) {
        const auto& fault = dem.faults[raw];
        validate_canonical_targets(fault.detectors, dem.detectors.size(), "detector");
        validate_canonical_targets(fault.observables, dem.observable_bases.size(), "observable");
        const auto fault_prior = ParityPrior::from_probability(fault.probability);
        std::array<Effect, 2> effects;
        for (const auto detector : fault.detectors) {
            effects[basis_index(dem.detectors[detector].basis)].first.push_back(detector_rows[detector]);
        }
        for (const auto observable : fault.observables) {
            effects[basis_index(dem.observable_bases[observable])].second.push_back(observable);
        }
        for (std::size_t index = 0; index < projection.sectors.size(); ++index) {
            auto& effect = effects[index];
            if (effect.first.empty() && effect.second.empty()) {
                continue;
            }
            auto& sector = projection.sectors[index];
            const auto [entry, inserted] = variables_by_effect[index].try_emplace(
                std::move(effect), sector.variables.size());
            if (inserted) {
                sector.variables.push_back({entry->first.first, entry->first.second, {}, {}});
            }
            const auto variable = entry->second;
            sector.raw_to_variable[raw] = variable;
            sector.variables[variable].raw_fault_ids.push_back(raw);
            sector.variables[variable].prior.add(fault_prior);
        }
    }
    verify_projection(dem, projection);
    return projection;
}

}  // namespace chromalift
