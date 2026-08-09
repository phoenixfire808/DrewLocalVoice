cmake_minimum_required(VERSION 3.21)
project(glitchscribe_native_benchmark LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(CT2_SOURCE_DIR "C:/ct2" CACHE PATH "CTranslate2 source tree")
set(CT2_BUILD_DIR "C:/ct2-build" CACHE PATH "CTranslate2 build tree")

add_executable(glitchscribe_native_benchmark main.cpp)
target_include_directories(glitchscribe_native_benchmark PRIVATE
  "${CT2_SOURCE_DIR}/include"
  "${CT2_SOURCE_DIR}/third_party"
)
target_link_directories(glitchscribe_native_benchmark PRIVATE
  "${CT2_BUILD_DIR}/Release"
)
target_link_libraries(glitchscribe_native_benchmark PRIVATE ctranslate2)

if (MSVC)
  target_compile_options(glitchscribe_native_benchmark PRIVATE /W4 /EHsc)
endif()

add_custom_command(TARGET glitchscribe_native_benchmark POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
    "${CT2_BUILD_DIR}/Release/ctranslate2.dll"
    "$<TARGET_FILE_DIR:glitchscribe_native_benchmark>/ctranslate2.dll"
)
