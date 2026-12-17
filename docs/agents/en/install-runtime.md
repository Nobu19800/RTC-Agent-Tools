# Install runtime environments

Identify the intended host and architecture. On Ubuntu or inside WSL2 check `/etc/os-release` and `dpkg --print-architecture`; identify the WSL distribution on Windows with `wsl --list --verbose`. Record the versions and locations actually used.

## OpenRTM-aist

- **Windows** — Select the newest compatible MSI from the [official installer directory](https://packages.openrtm.org/pub/Windows/OpenRTM-aist/). Reuse compatible Visual Studio with C++ desktop development, Python, and CMake. Install missing prerequisites and confirm the architecture, tools, SDK, and Python imports used by deployment.
- **Ubuntu and WSL2** — Use the [official Linux procedure](https://openrtm.org/ja/doc/installation/install_2_1/install_linux_2_1/install_2_1/). Download and inspect `openrtm2_install_ubuntu.sh` from the upstream repository, then run it with Bash on the intended host. For supported ROS2Transport packages, prepare the compatible ROS 2 installation first and use the documented `-l all --ros2` option.
- <a id="c-openrtm-aist-in-wsl2"></a>**C++ on WSL2** — After setting up APT, check `apt-cache policy openrtm2`. Build and use the upstream C++ runtime when the candidate is `2.1.0-0`. Use a newer APT package when it meets the service-port interoperability requirement below.

<a id="service-port-interop"></a>
### OpenRTM service-port interoperability

Use builds containing [C++ PR #1256](https://github.com/OpenRTM/OpenRTM-aist/pull/1256) and [Python PR #353](https://github.com/OpenRTM/OpenRTM-aist-Python/pull/353). Select packaged builds only after confirming these changes and the factories are available in the runtime the RTC will actually load. This condition also applies when selecting a newer APT package.

If compatible packages cannot be confirmed, build C++ revision `4388d03d3c4cf581d0ec21ee72cfc023adb09fe4` and Python revision `3ee2b0a0bf59285478cf9e507d8593f4a23108d4` in isolated locations. On WSL2 use `~/rtc-agent-deps/service-port/cpp` as the CMake install prefix, and install Python with `python3 -m pip install --no-deps --target ~/rtc-agent-deps/service-port/python <Python source directory>`. Select the same C++ prefix for configuration, compilation and runtime.

On WSL2, run the following from the RTC-Agent-Tools root and build or launch the RTCs in that same shell. When launching from Windows, source it in the WSL shell that starts the RTC. Verify the actual Python import location and both factories, and check which library the C++ executable loads.

```bash
source scripts/use_service_port_openrtm.sh
```

For an external service such as a ROS 2 service, also build or install and load the adapter for the selected middleware and service type before connecting the single service port.

## ROS 2 on Ubuntu and WSL2

Use Humble for Ubuntu 22.04 Jammy, Jazzy for 24.04 Noble, and Lyrical for 26.04 Resolute. Respect the approved design or Recipe's required distribution by selecting a compatible Ubuntu host. Reuse a compatible installation. For new installations, check the UTF-8 locale and Universe, configure `ros2-apt-source`, and install the matching `ros-<distro>-ros-base` or `ros-<distro>-desktop` when GUI tools are required. Source `/opt/ros/<distro>/setup.bash`, run `ros2 doctor --report`, and check required package executables. [Official ROS APT setup](https://github.com/ros2/ros2_documentation/blob/rolling/source/Get-Started/Installation/_Apt-Repositories.rst)

## Hakoniwa on Ubuntu and WSL2

Start with the [Business Pack AGENTS.md](https://github.com/hakoniwalab/hakoniwa-business-pack/blob/main/AGENTS.md). Prepare the selected Recipe's Workspace and Foundation, including its native bindings, PDU configuration, viewer dependencies and preflight checks.

<a id="git-installation"></a>
## Git

Before cloning RTC-Agent-Tools or component repositories, run `git --version` in the shell that will run `git clone`. If it succeeds, reuse the installed Git. Otherwise, install Git in that environment:

| Environment | Installation |
| --- | --- |
| Windows (PowerShell) | Run `winget install --id Git.Git --exact --source winget`. If WinGet is unavailable, use the standalone installer for the host architecture from [Git for Windows](https://git-scm.com/install/win). Open a new PowerShell session to pick up PATH changes. |
| Ubuntu | Run `sudo apt update`, then `sudo apt install git` using the Ubuntu package repositories. [Git for Linux](https://git-scm.com/install/linux.html) |
| WSL2 (Ubuntu) | Open the Ubuntu distribution that will perform the clone, then run `sudo apt update` and `sudo apt install git` inside its shell. Check and use the Linux `git` in that distribution. |

Run `git --version` again in the target shell before cloning. For the first clone of RTC-Agent-Tools, this check takes place before the local copy of this guide is available.

<a id="openrtm-lua-rtm-lua"></a>
<a id="rtm-lua-installation"></a>

## OpenRTM Lua (RTM-Lua)

Reuse a compatible Lua 5.1 and LuaRocks installation when available. Choose the interpreter that will run the RTC and install rocks for that same Lua version and architecture.

- **Recommended on Windows:** Extract `openrtm-lua-0.5.0-cc-x64-lua5.1.zip` (RTM-Lua 0.5.0 x64, Lua 5.1, `corba_cdr`) to a writable directory and use it as `RTM_LUA_DIR`. The ZIP requires no administrator rights. Lua for Windows and `luarocks install openrtm 0.4-12` are an alternative for deployments that require the older setup. [Official downloads](https://nobu19800.github.io/RTM-Lua/docs/download.html) · [Windows LuaRocks instructions](https://nobu19800.github.io/RTM-Lua/docs/Windows.html)
- **Ubuntu / WSL2:** Inside the target Ubuntu environment, run `sudo apt-get install lua5.1 luarocks`, then `sudo luarocks --lua-version=5.1 install openrtm`. If loading RTM-Lua fails because OiL was omitted, follow the upstream fallback `sudo luarocks --lua-version=5.1 install oil` and recheck the load. [Official Ubuntu instructions](https://nobu19800.github.io/RTM-Lua/docs/Ubuntu.html)
- **Windows-generated batches with RTM-Lua 0.5.0:** Always check `lua/openrtm/Manager.lua` before deployment. Back up an unpatched file and replace `local uriport = uriobj.getPort()` with `local uriport = tonumber(uriobj:getPort())`. The Windows-generated fixed endpoints require the corrected implementation. Apply the same check in WSL2 when specifying an endpoint.
- **UUID on WSL2 with RTM-Lua 0.5-3:** Pin `uuid` to `0.2-1` in the same Lua 5.1 rock tree as `openrtm`. For a user tree at `$HOME/.local/rtm-lua`, run `luarocks --lua-version=5.1 --tree="$HOME/.local/rtm-lua" install uuid 0.2-1` and verify the selected version with `luarocks --lua-version=5.1 --tree="$HOME/.local/rtm-lua" list uuid`. UUID 1.0.0-1 requires RNG configuration that this RTM-Lua version does not perform. If the OpenRTM source rock fails to unpack, use the official checkout and build its rockspec with `luarocks --lua-version=5.1 --tree="$HOME/.local/rtm-lua" make spec/openrtm-0.5-3.rockspec`.

In the target shell verify `lua -v` (or `lua5.1 -v`) and `lua5.1 -e 'assert(require("openrtm"))'` using the selected executable name. If connecting to other OpenRTM implementations, check that the chosen RTM-Lua distribution supports the required standard DataPort transport, such as `corba_cdr`. Apply the shared NameService and advertised endpoint rules in [Runtime](runtime.md). Do not assume that RTM-Lua exposes custom serializer configuration. Prefer an RTC with matching port types for Lua examples, or document the conversion on a runtime that supports it. [Upstream transport variants](https://nobu19800.github.io/RTM-Lua/docs/#ダウンロード)

For RTM-Lua interoperation, inspect the live port profiles if rtshell rejects a connection that appears compatible. When the profiles confirm matching types, directions, and transport, a scoped `PortService.connect` call can establish the approved connection. Check its return code and verify the receiver's actual values. With console samples, activate the receivers before the sender. If logs are redirected, use unbuffered output when checking for the final received sample. See the [Windows and WSL2 example](../../lua-rtc-checks.md#windows-と-wsl2-での-rtc-間通信).

## Commands and formats from the original guide

```bash
curl -fL https://raw.githubusercontent.com/OpenRTM/OpenRTM-aist/master/scripts/openrtm2_install_ubuntu.sh -o openrtm2_install_ubuntu.sh
less openrtm2_install_ubuntu.sh
bash openrtm2_install_ubuntu.sh
dpkg -l 'openrtm2*'
```

```bash
(
  set -e -o pipefail
  . /etc/os-release
  test "$ID" = ubuntu
  case "$VERSION_CODENAME" in
    jammy)    rtc_ros_distro=humble ;;
    noble)    rtc_ros_distro=jazzy ;;
    resolute) rtc_ros_distro=lyrical ;;
    *) printf 'Unsupported Ubuntu release: %s\n' "$VERSION_CODENAME" >&2; exit 1 ;;
  esac
  sudo apt update
  sudo apt install curl python3 software-properties-common
  sudo add-apt-repository universe
  if ! dpkg-query -W -f='${Status}\n' ros2-apt-source 2>/dev/null | grep -qx 'install ok installed'; then
    rtc_ros_source_version=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest |
      python3 -c 'import json, sys; print(json.load(sys.stdin)["tag_name"])')
    test -n "$rtc_ros_source_version"
    rtc_ros_deb=$(mktemp --suffix=.deb)
    trap 'rm -f -- "$rtc_ros_deb"' EXIT
    curl -fL "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${rtc_ros_source_version}/ros2-apt-source_${rtc_ros_source_version}.${VERSION_CODENAME}_all.deb" -o "$rtc_ros_deb"
    sudo dpkg -i "$rtc_ros_deb"
  fi
  sudo apt update
  apt-cache policy "ros-${rtc_ros_distro}-ros-base"
  sudo apt install "ros-${rtc_ros_distro}-ros-base"
)
```

```bash
source /opt/ros/jazzy/setup.bash
ros2 doctor --report
```

[Detailed original guide (Japanese)](../ja/install-runtime.md)
