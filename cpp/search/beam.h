// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <vector>

#include "search/relift.h"

namespace chromalift {

struct ReliftPolicy {
    std::size_t beam_width = 32;
    std::size_t relift_depth = 0;
    bool early_stopping = true;
};

struct ReliftSearch {
    std::vector<Candidate> beam;
    std::size_t iterations = 0;
    std::vector<double> minimum_history;
};

std::vector<Candidate> top_beam(std::vector<Candidate> candidates, std::size_t width);
ReliftSearch search_relift(std::vector<Candidate> seeds, const ReliftPolicy& policy,
                           ReliftOperator& relift, bool capture_history = false);

}  // namespace chromalift
