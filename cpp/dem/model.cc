// SPDX-License-Identifier: Apache-2.0

#include "dem/model.h"

#include <utility>

namespace chromalift {

CompiledModel::CompiledModel(GlobalDem input, SupportPolicy support_policy, std::string raw_hash,
                             std::string compiled_hash)
    : raw(std::move(input)),
      projection(project_css(raw)),
      colors{build_color_decompositions(raw, projection.sectors[0], support_policy),
             build_color_decompositions(raw, projection.sectors[1], support_policy)},
      policy(support_policy),
      source_dem_sha256(std::move(raw_hash)),
      model_hash(std::move(compiled_hash)) {}

}  // namespace chromalift
