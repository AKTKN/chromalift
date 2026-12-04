// SPDX-License-Identifier: Apache-2.0

#include <algorithm>
#include <memory>
#include <utility>

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "decoder/decoder.h"

namespace py = pybind11;
using namespace pybind11::literals;

namespace chromalift {
namespace {

py::dict candidate_record(std::size_t color, const ColorAttempt& attempt) {
    const auto& candidate = attempt.candidate;
    py::dict record("color"_a=color, "restriction_feasible"_a=attempt.restriction_feasible,
                    "restriction_edges"_a=attempt.restriction_edges, "lift_feasible"_a=candidate.has_value());
    record["support"] = candidate ? py::cast(candidate->support) : py::none();
    record["observables"] = candidate ? py::cast(candidate->observables) : py::none();
    record["css_score"] = candidate ? py::cast(candidate->css_score) : py::none();
    record["lift_weight"] = candidate ? py::cast(candidate->lift_weight) : py::none();
    return record;
}

py::list trace_records(const std::vector<ShotTrace>& traces) {
    py::list records;
    for (const auto& shot : traces) {
        py::dict sectors;
        for (std::size_t index = 0; index < shot.sectors.size(); ++index) {
            const auto& sector = shot.sectors[index];
            py::list candidates;
            for (std::size_t color = 0; color < sector.attempts.size(); ++color) {
                candidates.append(candidate_record(color, sector.attempts[color]));
            }
            py::object selected = sector.selected_color == kNoIndex ? py::none() : py::cast(sector.selected_color);
            sectors[index == 0 ? "X" : "Z"] = py::dict("selected_color"_a=selected, "candidates"_a=candidates);
        }
        records.append(py::dict("sectors"_a=sectors, "css_score"_a=shot.css_score));
    }
    return records;
}

std::pair<py::array_t<bool>, DecodeResult> decode(Decoder& decoder, const py::array& samples, bool trace) {
    const auto detector_count = decoder.model().raw.detectors.size();
    if (samples.ndim() != 2 || static_cast<std::size_t>(samples.shape(1)) != detector_count ||
        !samples.dtype().is(py::dtype::of<std::uint8_t>()) || !(samples.flags() & py::array::c_style)) {
        throw py::value_error("Expected a contiguous uint8 matrix in original detector order");
    }
    const auto shots = samples.shape(0);
    const auto size = static_cast<std::size_t>(samples.size());
    std::vector<std::uint8_t> owned(size);
    if (size) {
        std::copy_n(static_cast<const std::uint8_t*>(samples.data()), size, owned.data());
    }
    DecodeResult result;
    {
        py::gil_scoped_release release;
        result = decoder.decode_batch(static_cast<std::size_t>(shots), owned, trace);
    }

    const auto observable_count = static_cast<py::ssize_t>(decoder.model().raw.observable_bases.size());
    py::array_t<bool> predictions({shots, observable_count});
    if (!result.predictions.empty()) {
        std::copy(result.predictions.begin(), result.predictions.end(), predictions.mutable_data());
    }
    return {std::move(predictions), std::move(result)};
}

}  // namespace

void bind_decoder(py::module_& module) {
    py::class_<Decoder>(module, "_Decoder")
        .def(py::init([](std::shared_ptr<CompiledModel> model) {
            return std::make_unique<Decoder>(std::move(model));
        }), "model"_a)
        .def("decode_batch", [](Decoder& decoder, const py::array& samples) {
            return decode(decoder, samples, false).first;
        }, "samples"_a)
        .def("decode_batch_details", [](Decoder& decoder, const py::array& samples) {
            auto [predictions, outcome] = decode(decoder, samples, true);
            return py::make_tuple(std::move(predictions), trace_records(outcome.traces));
        }, "samples"_a);
}

}  // namespace chromalift
