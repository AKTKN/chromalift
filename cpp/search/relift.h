// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <span>
#include <vector>

#include "decoder/baseline.h"
#include "dem/color.h"

namespace chromalift {

// Returns the odd Stage 1 edge IDs under the target color's projection.
// An excluded source makes the parent incompatible with the target graph.
std::optional<std::vector<std::size_t>> project_for_relift(
    std::span<const std::size_t> support, const ColorDecomposition& color);

struct ReliftStats {
    std::size_t calls = 0;
    std::size_t cache_hits = 0;
    std::size_t incompatible = 0;
};

// One instance owns the cache for one sector syndrome and one Stage 2 context.
// The decoder and the corresponding immutable graphs must outlive this instance.
class ReliftOperator final {
public:
    ReliftOperator(SectorDecoder& decoder, const std::array<ColorDecomposition, 3>& colors,
                   std::span<const std::uint8_t> syndrome);

    // Seed with the initial attempts from this shot and Stage 2 weight context.
    void remember(std::span<const ColorAttempt> initial);
    std::optional<Candidate> expand(const Candidate& parent, std::size_t color, std::size_t layer);
    const ReliftStats& stats() const { return stats_; }

private:
    SectorDecoder& decoder_;
    const std::array<ColorDecomposition, 3>& colors_;
    const std::vector<std::uint8_t> syndrome_;
    std::array<std::map<std::vector<std::size_t>, std::optional<Candidate>>, 3> cache_;
    ReliftStats stats_;
};

}  // namespace chromalift
