// SPDX-License-Identifier: Apache-2.0

#include <algorithm>
#include <cmath>
#include <memory>
#include <utility>

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "correlation/conditional_prior.h"
#include "correlation/conditional_search.h"
#include "decoder/decoder.h"

namespace py = pybind11;
using namespace pybind11::literals;

namespace chromalift {
namespace {

py::dict candidate_record(const ColorAttempt& attempt) {
    const auto& candidate = attempt.candidate;
    py::dict record("color"_a=attempt.color, "member"_a=attempt.member,
                    "restriction_feasible"_a=attempt.restriction_feasible,
                    "restriction_edges"_a=attempt.restriction_edges, "lift_feasible"_a=candidate.has_value(),
                    "lift_called"_a=attempt.lift_called);
    record["restriction_weight"] = attempt.restriction_feasible ? py::cast(attempt.restriction_weight) : py::none();
    record["support"] = candidate ? py::cast(candidate->support) : py::none();
    record["observables"] = candidate ? py::cast(candidate->observables) : py::none();
    record["css_score"] = candidate ? py::cast(candidate->css_score) : py::none();
    record["lift_weight"] = candidate ? py::cast(candidate->lift_weight) : py::none();
    return record;
}

py::dict relift_candidate(const Candidate& candidate) {
    return py::dict("support"_a=candidate.support, "observables"_a=candidate.observables,
                    "css_score"_a=candidate.css_score, "color"_a=candidate.color,
                    "member"_a=candidate.member, "relift_depth"_a=candidate.relift_depth,
                    "lift_weight"_a=candidate.lift_weight);
}

const char* final_score_name(FinalScore score) {
    return score == FinalScore::GlobalFaultMwe ? "global_fault_mwe" : "css_base";
}

FinalScore parse_final_score(const std::string& name) {
    if (name == "css_base") {
        return FinalScore::CssBase;
    }
    if (name == "global_fault_mwe") {
        return FinalScore::GlobalFaultMwe;
    }
    throw py::value_error("final_score must be global_fault_mwe or css_base");
}

ColorSelection parse_color_selection(const std::string& name) {
    if (name == "independent") {
        return ColorSelection::Independent;
    }
    if (name == "lee_shared") {
        return ColorSelection::LeeShared;
    }
    throw py::value_error("color_selection must be independent or lee_shared");
}

py::dict raw_score_record(const JointScore& score) {
    return py::dict("feasible"_a=score.feasible, "raw_support"_a=score.raw_support,
                    "observables"_a=score.observables, "score"_a=score.score,
                    "quantized_weight"_a=score.quantized_weight);
}

py::dict pair_record(const PairSupports& supports) {
    return py::dict("x_support"_a=supports.sectors[0], "z_support"_a=supports.sectors[1]);
}

py::list pair_records(const std::vector<PairSupports>& pairs) {
    py::list records;
    for (const auto& supports : pairs) {
        records.append(pair_record(supports));
    }
    return records;
}

py::dict joint_record(const JointSearchResult& joint, double scale) {
    py::list beam;
    for (const auto& candidate : joint.beam) {
        auto pair = raw_score_record(candidate.score);
        pair["x_support"] = candidate.supports.sectors[0];
        pair["z_support"] = candidate.supports.sectors[1];
        beam.append(std::move(pair));
    }
    py::list directions;
    for (const auto& direction : joint.directions) {
        py::list expansions;
        for (const auto& expansion : direction.expansions) {
            expansions.append(py::dict("conditioning_support"_a=expansion.conditioning_support,
                                       "target_supports"_a=expansion.target_supports));
        }
        directions.append(py::dict("conditioned_basis"_a=(direction.conditioned_basis == Basis::X ? "X" : "Z"),
                                    "expansions"_a=expansions, "beam"_a=pair_records(direction.beam)));
    }
    const auto& stats = joint.stats;
    return py::dict("beam"_a=beam, "initial_beam"_a=pair_records(joint.initial_beam),
                    "directions"_a=directions, "weight_scale"_a=scale,
                    "initial_pairs"_a=stats.initial_pairs, "score_calls"_a=stats.score_calls,
                    "cache_hits"_a=stats.cache_hits, "infeasible_pairs"_a=stats.infeasible_pairs,
                    "correlation_sweeps"_a=stats.correlation_sweeps, "contexts"_a=stats.contexts,
                    "infeasible_contexts"_a=stats.infeasible_contexts,
                    "conditional_stage1_calls"_a=stats.conditional_stage1_calls,
                    "conditional_stage2_calls"_a=stats.conditional_stage2_calls,
                    "conditional_relift_iterations"_a=stats.conditional_relift_iterations,
                    "conditional_relift_calls"_a=stats.conditional_relift_calls,
                    "conditional_relift_cache_hits"_a=stats.conditional_relift_cache_hits,
                    "early_stopped"_a=stats.early_stopped);
}

py::list trace_records(const std::vector<ShotTrace>& traces, const Decoder& decoder) {
    py::list records;
    for (const auto& shot : traces) {
        py::dict sectors;
        std::size_t stage1_calls = 0;
        std::size_t stage2_calls = 0;
        std::size_t relift_iterations = 0;
        ReliftStats relift;
        for (std::size_t index = 0; index < shot.sectors.size(); ++index) {
            const auto& sector = shot.sectors[index];
            py::list candidates;
            for (const auto& attempt : sector.attempts) {
                ++stage1_calls;
                stage2_calls += attempt.lift_called;
                candidates.append(candidate_record(attempt));
            }
            py::object selected = sector.selected_color == kNoIndex ? py::none() : py::cast(sector.selected_color);
            py::dict sector_record("selected_color"_a=selected, "candidates"_a=candidates);
            if (sector.selected_member != kNoIndex) {
                sector_record["selected_member"] = sector.selected_member;
            }
            if (!sector.search.beam.empty()) {
                py::list beam;
                for (const auto& candidate : sector.search.beam) {
                    beam.append(relift_candidate(candidate));
                }
                sector_record["beam"] = std::move(beam);
                sector_record["beam_minimum_history"] = sector.search.minimum_history;
                sector_record["relift_iterations"] = sector.search.iterations;
                sector_record["relift_calls"] = sector.relift.calls;
                sector_record["relift_cache_hits"] = sector.relift.cache_hits;
                sector_record["relift_incompatible"] = sector.relift.incompatible;
                relift_iterations += sector.search.iterations;
                relift.calls += sector.relift.calls;
                relift.cache_hits += sector.relift.cache_hits;
                relift.incompatible += sector.relift.incompatible;
            }
            sectors[index == 0 ? "X" : "Z"] = std::move(sector_record);
        }
        py::dict record("sectors"_a=sectors, "css_score"_a=shot.css_score,
                        "stage1_calls"_a=stage1_calls, "stage2_calls"_a=stage2_calls + relift.calls);
        record["score_kind"] = final_score_name(decoder.final_score());
        record["score"] = shot.css_score;
        if (shot.lee_shared) {
            const auto& shared = *shot.lee_shared;
            record["selected_shared_color"] = shared.color;
            record["color_selection_weights"] = py::tuple(py::cast(shared.weights));
            record["stage1_weight_scales"] = py::tuple(py::cast(shared.stage1_scales));
            record["stage2_weight_scales"] = py::tuple(py::cast(shared.stage2_scales));
            record["stage1_calls"] = shared.weights.size();
            record["stage2_calls"] = shared.stage2_calls;
        }
        if (shot.joint) {
            const auto& joint = *shot.joint;
            record["joint"] = joint_record(joint, decoder.joint_weight_scale());
            record["score"] = joint.beam.front().score.score;
            record["initial_stage1_calls"] = stage1_calls;
            record["initial_stage2_calls"] = stage2_calls + relift.calls;
            record["stage1_calls"] = stage1_calls + joint.stats.conditional_stage1_calls;
            record["stage2_calls"] = stage2_calls + relift.calls + joint.stats.conditional_stage2_calls;
        }
        if (decoder.relift().relift_depth > 0) {
            record["relift_iterations"] = relift_iterations;
            record["relift_calls"] = relift.calls;
            record["relift_cache_hits"] = relift.cache_hits;
            record["relift_incompatible"] = relift.incompatible;
        }
        records.append(std::move(record));
    }
    return records;
}

std::pair<py::array_t<bool>, DecodeResult> decode(Decoder& decoder, const py::array& samples,
                                                const py::array& shot_ids, bool trace, bool metrics = false) {
    const auto detector_count = decoder.model().raw.detectors.size();
    if (samples.ndim() != 2 || static_cast<std::size_t>(samples.shape(1)) != detector_count ||
        !samples.dtype().is(py::dtype::of<std::uint8_t>()) || !(samples.flags() & py::array::c_style)) {
        throw py::value_error("Expected a contiguous uint8 matrix in original detector order");
    }
    const auto shots = samples.shape(0);
    if (shot_ids.ndim() != 1 || shot_ids.shape(0) != shots ||
        !shot_ids.dtype().is(py::dtype::of<std::int64_t>()) || !(shot_ids.flags() & py::array::c_style)) {
        throw py::value_error("Expected one contiguous int64 shot ID per detector row");
    }
    const auto size = static_cast<std::size_t>(samples.size());
    std::vector<std::uint8_t> owned(size);
    std::vector<std::int64_t> ids(static_cast<std::size_t>(shots));
    if (size) {
        std::copy_n(static_cast<const std::uint8_t*>(samples.data()), size, owned.data());
    }
    if (shots) {
        std::copy_n(static_cast<const std::int64_t*>(shot_ids.data()), shots, ids.data());
    }
    DecodeResult result;
    {
        py::gil_scoped_release release;
        result = decoder.decode_batch(owned, ids, trace, metrics);
    }

    const auto observable_count = static_cast<py::ssize_t>(decoder.model().raw.observable_bases.size());
    py::array_t<bool> predictions({shots, observable_count});
    if (!result.predictions.empty()) {
        std::copy(result.predictions.begin(), result.predictions.end(), predictions.mutable_data());
    }
    return {std::move(predictions), std::move(result)};
}

template <typename Value>
py::array_t<Value> metric_column(const std::vector<ShotMetrics>& metrics, Value ShotMetrics::* field) {
    py::array_t<Value> column(static_cast<py::ssize_t>(metrics.size()));
    auto* values = column.mutable_data();
    for (std::size_t row = 0; row < metrics.size(); ++row) {
        values[row] = metrics[row].*field;
    }
    return column;
}

py::dict metric_columns(const std::vector<ShotMetrics>& metrics) {
    return py::dict(
        "stage1_calls"_a=metric_column(metrics, &ShotMetrics::stage1_calls),
        "stage2_calls"_a=metric_column(metrics, &ShotMetrics::stage2_calls),
        "relift_iterations"_a=metric_column(metrics, &ShotMetrics::relift_iterations),
        "relift_cache_hits"_a=metric_column(metrics, &ShotMetrics::relift_cache_hits),
        "correlation_calls"_a=metric_column(metrics, &ShotMetrics::correlation_calls),
        "joint_score_calls"_a=metric_column(metrics, &ShotMetrics::joint_score_calls),
        "joint_score_cache_hits"_a=metric_column(metrics, &ShotMetrics::joint_score_cache_hits),
        "infeasible_pairs"_a=metric_column(metrics, &ShotMetrics::infeasible_pairs),
        "retained_joint_pairs"_a=metric_column(metrics, &ShotMetrics::retained_joint_pairs));
}

std::vector<double> perturbation_weights(const std::vector<double>& probabilities, double alpha,
                                        std::uint64_t seed, std::uint64_t shot, std::uint64_t stream,
                                        std::size_t member) {
    if (!std::isfinite(alpha) || alpha < 0.0 || alpha > 1.0) {
        throw py::value_error("perturbation_alpha must be finite and in [0, 1]");
    }
    std::vector<ParityPrior> priors;
    std::vector<double> weights;
    for (const double probability : probabilities) {
        priors.push_back(ParityPrior::from_probability(probability));
    }
    if (member == 0 || alpha == 0) {
        for (const auto prior : priors) {
            if (prior.minority > 0) {
                weights.push_back(prior.log_odds());
            }
        }
        return weights;
    }
    validate_stage1_perturbation(priors, alpha);
    auto rng = stage1_generator(seed, shot, stream);
    for (std::size_t j = 0; j < member; ++j) {
        sample_stage1_weights(priors, alpha, rng, weights);
    }
    return weights;
}

Basis conditional_basis(const std::string& label) {
    if (label == "X") {
        return Basis::X;
    }
    if (label == "Z") {
        return Basis::Z;
    }
    throw py::value_error("conditioned_basis must be X or Z");
}

py::dict context_record(const ConditionalContext& context) {
    py::list priors;
    for (const auto& prior : context.target_priors) {
        priors.append(py::dict("probability"_a=prior.probability(), "minority"_a=prior.minority,
                              "inverted"_a=prior.inverted, "log_odds"_a=prior.log_odds()));
    }
    const bool from_x = context.conditioned_basis == Basis::X;
    return py::dict("model_hash"_a=context.model_hash, "conditioned_basis"_a=(from_x ? "X" : "Z"),
                    "target_basis"_a=(from_x ? "Z" : "X"), "conditioning_support"_a=context.conditioning_support,
                    "feasible"_a=context.feasible, "target_priors"_a=priors,
                    "weight_scheme"_a="opposite-parity/v1");
}

py::dict conditional_record(const ConditionalCandidates& result) {
    py::list beam;
    for (const auto& candidate : result.beam) {
        auto record = relift_candidate(candidate);
        record["rescored"] = candidate.rescored;
        if (candidate.rescored) {
            record["lift_weight"] = py::none();
        }
        beam.append(std::move(record));
    }
    py::list attempts;
    for (const auto& attempt : result.attempts) {
        attempts.append(candidate_record(attempt));
    }
    return py::dict("context"_a=context_record(result.context), "beam"_a=beam, "attempts"_a=attempts,
                    "stage1_calls"_a=result.stage1_calls, "stage2_calls"_a=result.stage2_calls,
                    "relift_iterations"_a=result.relift_iterations, "relift_calls"_a=result.relift.calls,
                    "relift_cache_hits"_a=result.relift.cache_hits, "relift_incompatible"_a=result.relift.incompatible);
}

}  // namespace

void bind_decoder(py::module_& module) {
    py::register_exception<NoFeasiblePairError>(module, "NoFeasiblePairError", PyExc_ValueError);
    py::class_<Decoder>(module, "_Decoder")
        .def(py::init([](std::shared_ptr<CompiledModel> model, std::size_t members, double alpha, std::uint64_t seed,
                         std::size_t beam_width, std::size_t relift_depth, bool early_stopping,
                         const std::string& final_score, std::size_t rounds, std::size_t correlation_beam_width,
                         std::size_t conditional_relift_depth, const std::string& color_selection) {
            const auto score = parse_final_score(final_score);
            const auto selection = parse_color_selection(color_selection);
            py::gil_scoped_release release;
            return std::make_unique<Decoder>(std::move(model), PerturbationConfig{members, alpha, seed},
                                             ReliftPolicy{beam_width, relift_depth, early_stopping}, score,
                                             JointPolicy{rounds, correlation_beam_width, conditional_relift_depth},
                                             selection);
        }), "model"_a, "ensemble_size"_a, "perturbation_alpha"_a, "perturbation_seed"_a,
            "beam_width"_a, "relift_depth"_a, "early_stopping"_a, "final_score"_a,
            "correlation_rounds"_a, "correlation_beam_width"_a, "conditional_relift_depth"_a,
            py::kw_only(), "color_selection"_a="independent")
        .def_property_readonly("ensemble_size", [](const Decoder& decoder) { return decoder.perturbation().ensemble_size; })
        .def_property_readonly("perturbation_alpha", [](const Decoder& decoder) { return decoder.perturbation().alpha; })
        .def_property_readonly("perturbation_seed", [](const Decoder& decoder) { return decoder.perturbation().seed; })
        .def_property_readonly("beam_width", [](const Decoder& decoder) { return decoder.relift().beam_width; })
        .def_property_readonly("relift_depth", [](const Decoder& decoder) { return decoder.relift().relift_depth; })
        .def_property_readonly("early_stopping", [](const Decoder& decoder) { return decoder.relift().early_stopping; })
        .def_property_readonly("final_score", [](const Decoder& decoder) { return final_score_name(decoder.final_score()); })
        .def_property_readonly("color_selection", [](const Decoder& decoder) {
            return decoder.color_selection() == ColorSelection::LeeShared ? "lee_shared" : "independent";
        })
        .def_property_readonly("correlation_rounds", [](const Decoder& decoder) { return decoder.joint().correlation_rounds; })
        .def_property_readonly("correlation_beam_width", [](const Decoder& decoder) { return decoder.joint().correlation_beam_width; })
        .def_property_readonly("conditional_relift_depth", [](const Decoder& decoder) { return decoder.joint().conditional_relift_depth; })
        .def("workspace_builds", &Decoder::workspace_builds)
        .def("decode_batch", [](Decoder& decoder, const py::array& samples, const py::array& shot_ids) {
            return decode(decoder, samples, shot_ids, false).first;
        }, "samples"_a, "shot_ids"_a)
        .def("decode_batch_details", [](Decoder& decoder, const py::array& samples, const py::array& shot_ids) {
            auto [predictions, outcome] = decode(decoder, samples, shot_ids, true);
            return py::make_tuple(std::move(predictions), trace_records(outcome.traces, decoder));
        }, "samples"_a, "shot_ids"_a)
        .def("decode_batch_metrics", [](Decoder& decoder, const py::array& samples, const py::array& shot_ids) {
            auto [predictions, outcome] = decode(decoder, samples, shot_ids, false, true);
            return py::make_tuple(std::move(predictions), metric_column(outcome.metrics, &ShotMetrics::score),
                                  metric_columns(outcome.metrics));
        }, "samples"_a, "shot_ids"_a);
    module.def("_stage1_weights", &perturbation_weights, "probabilities"_a, "alpha"_a, "seed"_a,
               "shot_id"_a, "stream_id"_a, "member"_a);

    py::class_<ConditionalContext>(module, "_ConditionalContext")
        .def_readonly("feasible", &ConditionalContext::feasible)
        .def("debug_dict", &context_record);
    py::class_<ConditionalPriorEngine>(module, "_ConditionalPriorEngine")
        .def(py::init([](const CompiledModel& model) {
            py::gil_scoped_release release;
            return std::make_unique<ConditionalPriorEngine>(model);
        }), "model"_a)
        .def("condition", [](const ConditionalPriorEngine& engine, const std::string& basis,
                              const std::vector<std::size_t>& support) {
            const auto label = conditional_basis(basis);
            py::gil_scoped_release release;
            return engine.condition(label, support);
        }, "conditioned_basis"_a, "conditioning_support"_a);
    module.def("_conditional_candidates", [](
        const CompiledModel& model, const ConditionalContext& context,
        const std::vector<std::uint8_t>& syndrome, std::vector<std::vector<std::size_t>> seed_supports,
        std::size_t beam_width, std::size_t relift_depth, bool early_stopping) {
        std::vector<Candidate> seeds;
        seeds.reserve(seed_supports.size());
        for (auto& support : seed_supports) {
            seeds.push_back({std::move(support), {}, 0.0, 0, 0});
        }
        auto result = [&] {
            py::gil_scoped_release release;
            return generate_conditional(model, context, syndrome, seeds,
                                        ReliftPolicy{beam_width, relift_depth, early_stopping}, true);
        }();
        return conditional_record(result);
    }, "model"_a, "context"_a, "target_syndrome"_a,
       "seed_supports"_a=std::vector<std::vector<std::size_t>>{}, "beam_width"_a=32,
       "relift_depth"_a=0, "early_stopping"_a=true);

    py::class_<JointScorer>(module, "_JointScorer")
        .def(py::init<const CompiledModel&>(), "model"_a, py::keep_alive<1, 2>())
        .def("score", [](JointScorer& scorer, const std::vector<std::size_t>& x,
                         const std::vector<std::size_t>& z, const std::vector<std::uint8_t>& syndrome) {
            auto result = raw_score_record(scorer.score(x, z, syndrome));
            result["weight_scale"] = scorer.weight_scale();
            return result;
        }, "x_support"_a, "z_support"_a, "raw_syndrome"_a)
        .def("workspace_builds", &JointScorer::workspace_builds);
}

}  // namespace chromalift
