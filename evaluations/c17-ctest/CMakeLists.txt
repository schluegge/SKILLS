cmake_minimum_required(VERSION 3.21)
project(elapsed LANGUAGES C)
add_executable(elapsed src/main.c)
set_target_properties(elapsed PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED ON C_EXTENSIONS OFF)
enable_testing()
foreach(case IN ITEMS minute remainder invalid)
  add_test(NAME "elapsed.${case}" COMMAND "${CMAKE_COMMAND}"
    "-Dprogram=$<TARGET_FILE:elapsed>" "-Dcase=${case}" -P "${CMAKE_CURRENT_SOURCE_DIR}/tests/elapsed.cmake")
endforeach()
