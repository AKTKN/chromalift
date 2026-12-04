// SPDX-License-Identifier: Apache-2.0

#include <memory>
#include <vector>

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "matching/matching.h"

namespace py = pybind11;

namespace chromalift {
void bind_decoder(py::module_& module);
void bind_model(py::module_& module);
}

namespace {

py::sequence sequence(py::handle value) {
    if (!PyList_CheckExact(value.ptr()) && !PyTuple_CheckExact(value.ptr())) {
        throw py::type_error("expected a list or tuple");
    }
    return py::reinterpret_borrow<py::sequence>(value);
}

size_t index(py::handle value, bool allow_boundary = false) {
    if (!PyLong_CheckExact(value.ptr())) {
        throw py::type_error("node IDs must be integers");
    }
    if (allow_boundary && value.equal(py::int_(-1))) {
        return chromalift::kBoundary;
    }
    const auto result = PyLong_AsSize_t(value.ptr());
    if (PyErr_Occurred()) {
        throw py::error_already_set();
    }
    if (result == chromalift::kBoundary) {
        throw py::value_error("node ID exceeds the supported range");
    }
    return result;
}

std::vector<chromalift::MatchingEdge> edges(py::handle value) {
    auto items = sequence(value);
    std::vector<chromalift::MatchingEdge> result;
    result.reserve(items.size());
    for (py::handle item : items) {
        auto endpoints = sequence(item);
        if (endpoints.size() != 2) {
            throw py::value_error("each edge must have two endpoints");
        }
        result.push_back({index(endpoints[0], true), index(endpoints[1], true)});
    }
    return result;
}

std::vector<double> weights(py::handle value) {
    auto items = sequence(value);
    std::vector<double> result;
    result.reserve(items.size());
    for (py::handle item : items) {
        if (!PyLong_CheckExact(item.ptr()) && !PyFloat_CheckExact(item.ptr())) {
            throw py::type_error("weights must be integers or floats");
        }
        result.push_back(PyFloat_AsDouble(item.ptr()));
        if (PyErr_Occurred()) {
            throw py::error_already_set();
        }
    }
    return result;
}

std::vector<size_t> nodes(py::handle value) {
    auto items = sequence(value);
    std::vector<size_t> result;
    result.reserve(items.size());
    for (py::handle item : items) {
        result.push_back(index(item));
    }
    return result;
}

}  // namespace

PYBIND11_MODULE(_chromalift, module) {
    using chromalift::GraphTopology;
    using chromalift::MatchingEngine;
    using chromalift::MatchingResult;

    module.attr("__version__") = CHROMALIFT_VERSION;
    module.attr("PYMATCHING_COMMIT") = CHROMALIFT_PYMATCHING_COMMIT;
    module.attr("PYMATCHING_PATCH_SHA256") = CHROMALIFT_PYMATCHING_PATCH_SHA256;

    chromalift::bind_model(module);
    chromalift::bind_decoder(module);

    py::class_<MatchingResult>(module, "_MatchingResult")
        .def_readonly("feasible", &MatchingResult::feasible)
        .def_readonly("edge_ids", &MatchingResult::edge_ids)
        .def_readonly("quantized_weight", &MatchingResult::quantized_weight)
        .def_readonly("weight", &MatchingResult::weight);

    py::class_<MatchingEngine>(module, "_MatchingEngine")
        .def(py::init([](py::handle num_nodes, py::handle topology, py::handle priors) {
            auto graph = std::make_shared<GraphTopology>(index(num_nodes), edges(topology));
            auto edge_weights = weights(priors);
            return std::make_unique<MatchingEngine>(std::move(graph), edge_weights);
        }), py::arg("num_nodes"), py::arg("edges"), py::arg("weights"))
        .def("solve", [](MatchingEngine& engine, py::handle odd_nodes) {
            return engine.solve(nodes(odd_nodes));
        }, py::arg("odd_nodes"))
        .def("set_weights", [](MatchingEngine& engine, py::handle edge_weights) {
            engine.set_weights(weights(edge_weights));
        }, py::arg("weights"))
        .def_property_readonly("weight_scale", &MatchingEngine::weight_scale);
}
