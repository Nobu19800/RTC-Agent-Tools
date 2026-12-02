if(CMAKE_GENERATOR MATCHES "Makefiles|^Ninja")
  set(_rtc_timer "${CMAKE_CURRENT_LIST_DIR}/cmake_timed_command.py")
  foreach(_rtc_language C CXX)
    set(CMAKE_${_rtc_language}_COMPILER_LAUNCHER
        "${RTC_AGENT_PYTHON};${_rtc_timer};${RTC_AGENT_TIMINGS};compile")
  endforeach()
  set_property(GLOBAL PROPERTY RULE_LAUNCH_LINK
    "\"${RTC_AGENT_PYTHON}\" \"${_rtc_timer}\" \"${RTC_AGENT_TIMINGS}\" link")
endif()
