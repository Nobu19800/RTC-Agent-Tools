#!/usr/bin/env bash
# Source this file in the shell that builds or runs project RTCs.
rtc_service_root=${1:-"$HOME/rtc-agent-deps/service-port"}
if ! compgen -G "$rtc_service_root/cpp/include/openrtm-*/rtm/ServiceTransportSupport.h" >/dev/null ||
   ! compgen -G "$rtc_service_root/cpp/lib/libRTC2.so*" >/dev/null ||
   [[ ! -f "$rtc_service_root/python/OpenRTM_aist/ServiceTransport.py" ]]; then
    printf 'Service-port OpenRTM builds are incomplete under %s\n' "$rtc_service_root" >&2
    unset rtc_service_root
    return 1
fi

export RTM_ROOT="$rtc_service_root/cpp"
export PATH="$RTM_ROOT/bin:$PATH"
export CMAKE_PREFIX_PATH="$RTM_ROOT${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
export PKG_CONFIG_PATH="$RTM_ROOT/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export LD_LIBRARY_PATH="$RTM_ROOT/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
rtc_service_py="$rtc_service_root/python"
# A target directory on PYTHONPATH does not process OpenRTM-aist.pth.
export PYTHONPATH="$rtc_service_py:$rtc_service_py/OpenRTM_aist:$rtc_service_py/OpenRTM_aist/utils:$rtc_service_py/OpenRTM_aist/RTM_IDL${PYTHONPATH:+:$PYTHONPATH}"
unset rtc_service_root rtc_service_py
