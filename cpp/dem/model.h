// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <string>

#include "dem/color.h"
#include "dem/projection.h"

namespace chromalift {

struct CompiledModel final {
    const GlobalDem raw;
    const CssProjection projection;
    const std::array<std::array<ColorDecomposition, 3>, 2> colors;
    const SupportPolicy policy;
    const std::string source_dem_sha256;
    const std::string model_hash;

    CompiledModel(GlobalDem raw, SupportPolicy policy, std::string source_dem_sha256,
                  std::string model_hash);
};

}  // namespace chromalift
