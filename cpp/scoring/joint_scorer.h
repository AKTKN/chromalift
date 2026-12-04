// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <memory>
#include <span>
#include <vector>

#include "dem/model.h"

namespace chromalift {

struct JointScore {
    bool feasible = false;
    std::vector<std::size_t> raw_support;
    std::vector<std::size_t> observables;
    double score = std::numeric_limits<double>::infinity();
    std::int64_t quantized_weight = 0;
};

// Reusable reconstruction workspace for the original raw model. The immutable
// compiled model must outlive the scorer.
class JointScorer final {
public:
    explicit JointScorer(const CompiledModel& model);
    ~JointScorer();

    JointScorer(const JointScorer&) = delete;
    JointScorer& operator=(const JointScorer&) = delete;

    JointScore score(std::span<const std::size_t> x, std::span<const std::size_t> z,
                     std::span<const std::uint8_t> raw_syndrome);
    double weight_scale() const;
    std::size_t workspace_builds() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace chromalift
