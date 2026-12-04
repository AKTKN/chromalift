// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstddef>
#include <limits>
#include <string>
#include <vector>

namespace chromalift {

inline constexpr std::size_t kNoIndex = std::numeric_limits<std::size_t>::max();

enum class Basis : std::size_t { X = 0, Z = 1 };

struct DetectorMetadata {
    std::vector<double> coordinates;
    Basis basis;
    std::size_t color;
};

struct RawFault {
    double probability;
    std::vector<std::size_t> detectors;
    std::vector<std::size_t> observables;
    std::string tag;
};

struct GlobalDem {
    std::vector<DetectorMetadata> detectors;
    std::vector<Basis> observable_bases;
    std::vector<RawFault> faults;
};

// The location of a fault in the input and output vector is its source ID.
GlobalDem make_global_dem(std::vector<std::vector<double>> coordinates,
                          std::vector<Basis> observable_bases, std::vector<RawFault> faults);

struct ParityPrior {
    double minority = 0.0;
    bool inverted = false;

    static ParityPrior from_probability(double probability);
    void add(ParityPrior other);
    double probability() const;
    double log_odds() const;
};

struct CssVariable {
    std::vector<std::size_t> detectors;
    std::vector<std::size_t> observables;
    std::vector<std::size_t> raw_fault_ids;
    ParityPrior prior;
};

struct SectorProjection {
    Basis basis;
    std::vector<std::size_t> detector_ids;
    std::vector<std::size_t> observable_ids;
    std::vector<CssVariable> variables;
    std::vector<std::size_t> raw_to_variable;
};

struct CssProjection {
    std::array<SectorProjection, 2> sectors;
};

CssProjection project_css(const GlobalDem& dem);

}  // namespace chromalift
