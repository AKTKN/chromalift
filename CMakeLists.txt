cmake_minimum_required(VERSION 3.18)
project(chromalift VERSION 0.1.0 LANGUAGES CXX)

option(CHROMALIFT_BUILD_PYTHON "Build the Python extension" ON)
option(CHROMALIFT_BUILD_TESTS "Build native tests" OFF)

set(CHROMALIFT_PYMATCHING_COMMIT "6f63b2b9474ba0fa7e511fe52bffdce858a06984")
file(SHA256 "${CMAKE_CURRENT_SOURCE_DIR}/third_party/pymatching/patches/wide-radius.patch"
    CHROMALIFT_PYMATCHING_PATCH_SHA256)
set(SPARSE_BLOSSOM third_party/pymatching/src/pymatching/sparse_blossom)
add_library(chromalift_native STATIC
    cpp/correlation/conditional_prior.cc
    cpp/correlation/conditional_search.cc
    cpp/decoder/decoder.cc
    cpp/decoder/baseline.cc
    cpp/decoder/lee_shared.cc
    cpp/dem/color.cc
    cpp/dem/model.cc
    cpp/dem/projection.cc
    cpp/matching/matching.cc
    cpp/matching/prior_matching.cc
    cpp/scoring/joint_scorer.cc
    cpp/search/beam.cc
    cpp/search/joint_search.cc
    cpp/search/perturbation.cc
    cpp/search/relift.cc
    ${SPARSE_BLOSSOM}/flooder/detector_node.cc
    ${SPARSE_BLOSSOM}/flooder/graph.cc
    ${SPARSE_BLOSSOM}/flooder/graph_fill_region.cc
    ${SPARSE_BLOSSOM}/flooder/graph_flooder.cc
    ${SPARSE_BLOSSOM}/flooder/match.cc
    ${SPARSE_BLOSSOM}/flooder_matcher_interop/compressed_edge.cc
    ${SPARSE_BLOSSOM}/flooder_matcher_interop/mwpm_event.cc
    ${SPARSE_BLOSSOM}/flooder_matcher_interop/region_edge.cc
    ${SPARSE_BLOSSOM}/matcher/alternating_tree.cc
    ${SPARSE_BLOSSOM}/matcher/mwpm.cc
    ${SPARSE_BLOSSOM}/search/search_detector_node.cc
    ${SPARSE_BLOSSOM}/search/search_flooder.cc
    ${SPARSE_BLOSSOM}/search/search_graph.cc
    ${SPARSE_BLOSSOM}/tracker/flood_check_event.cc
)
target_compile_features(chromalift_native PUBLIC cxx_std_20)
target_include_directories(chromalift_native PUBLIC cpp PRIVATE third_party/pymatching/src)
target_compile_definitions(chromalift_native PRIVATE pm=chromalift_private_pymatching)
set_target_properties(chromalift_native PROPERTIES
    CXX_VISIBILITY_PRESET hidden
    VISIBILITY_INLINES_HIDDEN ON
    POSITION_INDEPENDENT_CODE ON
)

if(CHROMALIFT_BUILD_PYTHON)
    set(PYBIND11_FINDPYTHON ON)
    find_package(Python 3.11 COMPONENTS Interpreter Development.Module REQUIRED)
    find_package(pybind11 3.1.0 EXACT CONFIG REQUIRED)
    pybind11_add_module(_chromalift cpp/bindings/decoder.cc cpp/bindings/model.cc cpp/bindings/module.cc)
    target_link_libraries(_chromalift PRIVATE chromalift_native)
    target_compile_definitions(_chromalift PRIVATE
        CHROMALIFT_VERSION="${PROJECT_VERSION}"
        CHROMALIFT_PYMATCHING_COMMIT="${CHROMALIFT_PYMATCHING_COMMIT}"
        CHROMALIFT_PYMATCHING_PATCH_SHA256="${CHROMALIFT_PYMATCHING_PATCH_SHA256}"
    )
    if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
        set(EXPORT_MAP "${CMAKE_CURRENT_SOURCE_DIR}/cpp/bindings/exports.map")
        target_link_options(_chromalift PRIVATE "LINKER:--version-script=${EXPORT_MAP}")
        set_property(TARGET _chromalift APPEND PROPERTY LINK_DEPENDS "${EXPORT_MAP}")
    endif()
    install(TARGETS _chromalift LIBRARY DESTINATION chromalift RUNTIME DESTINATION chromalift)
endif()

if(CHROMALIFT_BUILD_TESTS)
    enable_testing()
    add_executable(test_matching tests/cpp/test_matching.cc)
    target_link_libraries(test_matching PRIVATE chromalift_native)
    add_test(NAME matching_oracle COMMAND test_matching)
    add_executable(test_dem_model tests/cpp/test_dem_model.cc)
    target_link_libraries(test_dem_model PRIVATE chromalift_native)
    add_test(NAME dem_model_oracle COMMAND test_dem_model)
    add_executable(test_baseline tests/cpp/test_baseline.cc)
    target_link_libraries(test_baseline PRIVATE chromalift_native)
    add_test(NAME baseline_oracle COMMAND test_baseline)
    add_executable(test_perturbation tests/cpp/test_perturbation.cc)
    target_link_libraries(test_perturbation PRIVATE chromalift_native)
    add_test(NAME perturbation_oracle COMMAND test_perturbation)
    add_executable(test_relift tests/cpp/test_relift.cc)
    target_link_libraries(test_relift PRIVATE chromalift_native)
    add_test(NAME relift_oracle COMMAND test_relift)
    add_executable(test_conditional tests/cpp/test_conditional.cc)
    target_link_libraries(test_conditional PRIVATE chromalift_native)
    add_test(NAME conditional_oracle COMMAND test_conditional)
    add_executable(test_joint tests/cpp/test_joint.cc)
    target_link_libraries(test_joint PRIVATE chromalift_native)
    add_test(NAME joint_oracle COMMAND test_joint)
    set_tests_properties(matching_oracle dem_model_oracle baseline_oracle perturbation_oracle relift_oracle conditional_oracle
        joint_oracle PROPERTIES TIMEOUT 30)
endif()
