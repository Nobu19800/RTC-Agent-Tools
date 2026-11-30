cmake_minimum_required(VERSION 3.18)
project(HakoniwaTransport LANGUAGES CXX)

set(HAKONIWA_ROOT "" CACHE PATH "Hakoniwa Foundation install directory")
find_package(PkgConfig REQUIRED)
pkg_check_modules(OPENRTM REQUIRED openrtm2)
find_package(Threads REQUIRED)
find_library(HAKONIWA_ASSETS assets PATHS "${HAKONIWA_ROOT}/lib" NO_DEFAULT_PATH REQUIRED)

add_library(HakoniwaTransport MODULE HakoniwaTransport.cpp)
set_target_properties(HakoniwaTransport PROPERTIES PREFIX "")
target_compile_features(HakoniwaTransport PRIVATE cxx_std_17)
target_include_directories(HakoniwaTransport PRIVATE
  ${OPENRTM_INCLUDE_DIRS} "${HAKONIWA_ROOT}/include/hakoniwa")
target_link_directories(HakoniwaTransport PRIVATE ${OPENRTM_LIBRARY_DIRS})
target_link_libraries(HakoniwaTransport PRIVATE
  "${HAKONIWA_ASSETS}" RTC2 omniORB4 omniDynamic4 omnithread Threads::Threads)
