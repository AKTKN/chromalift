// SPDX-License-Identifier: Apache-2.0

#include <memory>
#include <stdexcept>
#include <tuple>
#include <utility>

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "dem/model.h"

namespace py = pybind11;
using namespace pybind11::literals;

namespace chromalift {
namespace {

const char* basis_label(Basis basis) {
    return basis == Basis::X ? "X" : "Z";
}

Basis parse_basis(const std::string& label) {
    if (label == "X") {
        return Basis::X;
    }
    if (label == "Z") {
        return Basis::Z;
    }
    throw std::invalid_argument("Observable bases must be X or Z in observable ID order");
}

SupportPolicy parse_policy(const std::string& policy) {
    if (policy == "strict") {
        return SupportPolicy::Strict;
    }
    if (policy == "lee_compatible") {
        return SupportPolicy::LeeCompatible;
    }
    throw std::invalid_argument("Unknown color support policy: " + policy);
}

py::list optional_ids(const std::vector<std::size_t>& values) {
    py::list result;
    for (auto value : values) {
        if (value == kNoIndex) {
            result.append(py::none());
        } else {
            result.append(value);
        }
    }
    return result;
}

py::list endpoints(const GraphTopology& topology) {
    auto index = [](std::size_t value) {
        return value == kBoundary ? py::int_(-1) : py::int_(value);
    };
    py::list result;
    for (const auto& edge : topology.edges()) {
        result.append(py::make_tuple(index(edge.first), index(edge.second)));
    }
    return result;
}

py::dict color_record(const ColorDecomposition& color) {
    py::list priors;
    py::list weights;
    for (const auto& prior : color.stage1_priors) {
        priors.append(prior.probability());
        weights.append(prior.log_odds());
    }
    return py::dict("color"_a=color.color, "restriction_detector_ids"_a=color.restriction_detector_ids,
                    "lift_detector_ids"_a=color.lift_detector_ids,
                    "stage1_edges"_a=endpoints(*color.stage1_topology),
                    "stage2_edges"_a=endpoints(*color.stage2_topology), "stage1_sources"_a=color.stage1_sources,
                    "stage1_probabilities"_a=priors, "stage1_log_odds"_a=weights,
                    "source_to_stage1"_a=optional_ids(color.source_to_stage1),
                    "source_to_stage2"_a=optional_ids(color.source_to_stage2),
                    "stage2_to_source"_a=color.stage2_to_source);
}

py::dict sector_record(const SectorProjection& sector, const std::array<ColorDecomposition, 3>& colors) {
    py::list variables;
    for (const auto& variable : sector.variables) {
        variables.append(py::dict("detectors"_a=variable.detectors, "observables"_a=variable.observables,
                                  "raw_fault_ids"_a=variable.raw_fault_ids,
                                  "probability"_a=variable.prior.probability(),
                                  "log_odds"_a=variable.prior.log_odds(),
                                  "minority"_a=variable.prior.minority, "inverted"_a=variable.prior.inverted));
    }
    py::list decompositions;
    for (const auto& color : colors) {
        decompositions.append(color_record(color));
    }
    return py::dict("detector_ids"_a=sector.detector_ids, "observable_ids"_a=sector.observable_ids,
                    "raw_to_variable"_a=optional_ids(sector.raw_to_variable), "variables"_a=variables,
                    "colors"_a=decompositions);
}

py::list raw_faults(const CompiledModel& model) {
    py::list faults;
    for (std::size_t id = 0; id < model.raw.faults.size(); ++id) {
        const auto& fault = model.raw.faults[id];
        faults.append(py::dict("id"_a=id, "probability"_a=fault.probability, "detectors"_a=fault.detectors,
                               "observables"_a=fault.observables, "tag"_a=fault.tag));
    }
    return faults;
}

py::dict debug_model(const CompiledModel& model) {
    py::list detectors;
    for (const auto& detector : model.raw.detectors) {
        detectors.append(py::dict("basis"_a=basis_label(detector.basis), "color"_a=detector.color,
                                  "coordinates"_a=detector.coordinates));
    }
    py::list observable_bases;
    for (const auto basis : model.raw.observable_bases) {
        observable_bases.append(basis_label(basis));
    }
    py::dict sectors;
    for (std::size_t i = 0; i < model.projection.sectors.size(); ++i) {
        const auto& sector = model.projection.sectors[i];
        sectors[basis_label(sector.basis)] = sector_record(sector, model.colors[i]);
    }
    return py::dict("num_detectors"_a=model.raw.detectors.size(),
                    "num_observables"_a=model.raw.observable_bases.size(), "detectors"_a=detectors,
                    "observable_bases"_a=observable_bases, "raw_faults"_a=raw_faults(model),
                    "source_dem_sha256"_a=model.source_dem_sha256, "model_hash"_a=model.model_hash,
                    "support_policy"_a=(model.policy == SupportPolicy::Strict ? "strict" : "lee_compatible"),
                    "sectors"_a=sectors);
}

using FaultTuple = std::tuple<double, std::vector<std::size_t>, std::vector<std::size_t>, std::string>;

std::shared_ptr<CompiledModel> compile_model(std::vector<std::vector<double>> coordinates,
                                             const std::vector<std::string>& observable_bases,
                                             std::vector<FaultTuple> events, const std::string& policy,
                                             std::string raw_hash, std::string model_hash) {
    py::gil_scoped_release release;
    std::vector<Basis> bases;
    bases.reserve(observable_bases.size());
    for (const auto& label : observable_bases) {
        bases.push_back(parse_basis(label));
    }
    const auto support_policy = parse_policy(policy);
    std::vector<RawFault> faults;
    faults.reserve(events.size());
    for (auto& [probability, detectors, observables, tag] : events) {
        faults.push_back({probability, std::move(detectors), std::move(observables), std::move(tag)});
    }
    auto raw = make_global_dem(std::move(coordinates), std::move(bases), std::move(faults));
    return std::make_shared<CompiledModel>(std::move(raw), support_policy, std::move(raw_hash),
                                          std::move(model_hash));
}

}  // namespace

void bind_model(py::module_& module) {
    py::class_<CompiledModel, std::shared_ptr<CompiledModel>>(module, "_CompiledModel")
        .def_property_readonly("num_detectors", [](const CompiledModel& model) { return model.raw.detectors.size(); })
        .def_property_readonly("num_observables", [](const CompiledModel& model) { return model.raw.observable_bases.size(); })
        .def_readonly("source_dem_sha256", &CompiledModel::source_dem_sha256)
        .def_readonly("model_hash", &CompiledModel::model_hash)
        .def("raw_faults", &raw_faults)
        .def("debug_dict", &debug_model);
    module.def("_compile_model", &compile_model, "coordinates"_a, "observable_bases"_a, "events"_a,
               "support_policy"_a, "source_dem_sha256"_a, "model_hash"_a);
}

}  // namespace chromalift
