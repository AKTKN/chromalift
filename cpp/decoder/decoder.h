// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <cstdint>
#include <memory>
#include <mutex>
#include <optional>
#include <span>
#include <stdexcept>
#include <vector>

#include "decoder/baseline.h"
#include "dem/model.h"
#include "search/beam.h"
#include "search/joint_search.h"
#include "search/perturbation.h"

namespace chromalift {

enum class FinalScore { CssBase, GlobalFaultMwe };

class NoFeasiblePairError : public std::invalid_argument {
public:
    using std::invalid_argument::invalid_argument;
};

struct SectorTrace {
    std::size_t selected_color = kNoIndex;
    std::size_t selected_member = kNoIndex;
    std::vector<ColorAttempt> attempts;
    ReliftSearch search;
    ReliftStats relift;
};

struct ShotTrace {
    double css_score = 0.0;
    std::array<SectorTrace, 2> sectors;
    std::optional<JointSearchResult> joint;
};

struct ShotMetrics {
    double score = 0.0;
    std::uint64_t stage1_calls = 0;
    std::uint64_t stage2_calls = 0;
    std::uint64_t relift_iterations = 0;
    std::uint64_t relift_cache_hits = 0;
    std::uint64_t correlation_calls = 0;
    std::uint64_t joint_score_calls = 0;
    std::uint64_t joint_score_cache_hits = 0;
    std::uint64_t infeasible_pairs = 0;
    std::uint64_t retained_joint_pairs = 0;
};

struct DecodeResult {
    std::vector<std::uint8_t> predictions;
    std::vector<ShotTrace> traces;
    std::vector<ShotMetrics> metrics;
};

class Decoder final {
public:
    Decoder(std::shared_ptr<const CompiledModel> model, PerturbationConfig perturbation, ReliftPolicy relift,
            FinalScore final_score = FinalScore::CssBase, JointPolicy joint = {});

    const CompiledModel& model() const { return *model_; }
    const PerturbationConfig& perturbation() const { return perturbation_; }
    const ReliftPolicy& relift() const { return relift_; }
    const JointPolicy& joint() const { return joint_; }
    FinalScore final_score() const { return final_score_; }
    double joint_weight_scale() const;
    std::pair<std::size_t, std::size_t> workspace_builds() const;
    DecodeResult decode_batch(std::span<const std::uint8_t> samples, std::span<const std::int64_t> shot_ids,
                              bool trace, bool capture_metrics = false);

private:
    const std::shared_ptr<const CompiledModel> model_;
    const PerturbationConfig perturbation_;
    const ReliftPolicy relift_;
    const FinalScore final_score_;
    const JointPolicy joint_;
    std::array<SectorDecoder, 2> sectors_;
    std::unique_ptr<JointScorer> joint_scorer_;
    std::unique_ptr<const ConditionalPriorEngine> conditional_priors_;
    mutable std::mutex mutex_;
};

}  // namespace chromalift
