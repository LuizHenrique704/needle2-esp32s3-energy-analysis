set(CMAKE_HOST_SYSTEM "Linux-6.18.65-1-cachyos-lts")
set(CMAKE_HOST_SYSTEM_NAME "Linux")
set(CMAKE_HOST_SYSTEM_VERSION "6.18.65-1-cachyos-lts")
set(CMAKE_HOST_SYSTEM_PROCESSOR "x86_64")

set(_CMAKE_INPUT_TOOLCHAIN_FILE [==[/home/luiz/esp/esp-idf/tools/cmake/toolchain-esp32s3.cmake]==])
set(_CMAKE_SYSTEM_TOOLCHAIN_FILE "/home/luiz/esp/esp-idf/tools/cmake/toolchain-esp32s3.cmake")
include("${_CMAKE_SYSTEM_TOOLCHAIN_FILE}")

set(CMAKE_SYSTEM "Generic")
set(CMAKE_SYSTEM_NAME "Generic")
set(CMAKE_SYSTEM_VERSION "")
set(CMAKE_SYSTEM_PROCESSOR "")

set(CMAKE_CROSSCOMPILING "TRUE")

set(CMAKE_SYSTEM_LOADED 1)
