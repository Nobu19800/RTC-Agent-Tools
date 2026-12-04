# Package a system to run in another environment

[日本語](../packaging.md)

## 1. Specify deployment targets

After approving the design in RTSystemDesigner, tell Codex or Claude Code the operating system, version, CPU architecture, and role of each target host. For example:

> Package the approved design for Windows x64 and Ubuntu 24.04 x64. Make the Ubuntu package buildable as a Docker image. Verify startup, data transfer, and shutdown using only the distribution folder.

For a distributed system, specify which components run on each host. The agent checks the design, gathers redistributable artifacts and dependencies, and documents separate prerequisites in the distribution README.

## 2. Review the distribution folder

The agent includes the approved design JSON, a README, launch and shutdown scripts, `rtc.conf`, component settings, and required models or data. The README lists targets, dependency versions and sources, startup order, NameService endpoints, and verification results. Scripts resolve paths from their own location so you can copy the whole folder to a new location.

| Windows RTC | Files to include |
| --- | --- |
| C++ | Release executables for the target CPU, required DLLs, and dynamically loaded plugins |
| Java | Compiled classes or an application JAR, dependency JARs, and a launcher that sets the classpath. Document the JDK or JRE and CORBA settings. |
| Python | Sources and `requirements.txt`. Document how to install OpenRTM-aist and omniORBpy for the target Python. |
| Lua | Sources, a `.rockspec`, the Lua runtime, RTM-Lua, and the required Lua modules, DLLs, and IDLs. The launcher uses the packaged `bin\lua.exe`. |

For Ubuntu and WSL2, the installer uses APT for available dependencies and builds the remaining dependencies from Git tags or commits. The Docker package includes a Dockerfile that runs the same setup and provides a launcher and configuration.

For multiple hosts, use separate directories such as `hosts/windows-pc/` and `hosts/ubuntu-pc/`. Each contains its own install, launch, shutdown, and configuration files. The README lists the host for each RTC, its NameService, and the connection order across hosts.

## 3. Run the distribution on the target

You can ask the agent to run the distribution after packaging:

> Copy the distribution folder to a separate working location and start it using its README. Check NameService registration, connections, input and output values, shutdown, and unregistration.

Use the launcher specified in the README, such as `run.cmd` on Windows. On Ubuntu or WSL2, run the installer (for example, `bash install-ubuntu.sh`) and then the launcher (for example, `bash run.sh`). For Docker, build from the distribution folder and run without mounting the original workspace. Check the distribution README for the actual commands, permissions, and startup order.

## Example distribution files and launch commands

This is the `build/distribution-check/` folder produced during verification. List the actual files and startup order in the README of each distribution.

| Directory | Packaged files |
| --- | --- |
| Root | `verify.py`, `requirements.txt`, `rtc.conf`, `run.cmd`, `run.sh`, `install-ubuntu.sh`, `openrtm-keyring.gpg`, and `Dockerfile` |
| `windows/cpp/` | `RaspberryPiMouseSimulatorComp.exe`, dependency DLLs including `RTC122_vc14_x64.dll`, `ode.dll`, and `drawstuff.dll`, plus `rtc.conf`, `RaspberryPiMouseSimulator.conf`, `test.csv`, and `run.cmd` |
| `windows/java/` | AddOffset classes in `classes/`, OpenRTM and ORB JARs in `lib/`, `rtc.conf`, and `run.cmd` |
| `windows/lua/` | `TimedLongLimiter.lua`, `limit.lua`, `timed-long-limiter-1.0-1.rockspec`, the Lua runtime in `bin/`, modules and dependencies in `lua/` and `clibs/`, `rtc.conf`, and `run.cmd` |

Open the distribution folder and run one of these commands on Windows. Start the NameService at `localhost:2809` for C++, or `127.0.0.1:28137` for Java and Lua. Set `JAVA_HOME` to a compatible JDK for Java. The isolated Python check uses no NameService.

```powershell
.\windows\cpp\run.cmd
.\windows\java\run.cmd
.\windows\lua\run.cmd
.\run.cmd
```

The C++, Java, and Lua launchers remain running until the RTC exits. In a second terminal, check registration with `rtls` and activate the RTC with `rtact` as needed. To shut down, use `rtdeact` and `rtexit`, then check both registration and process exit. The Python check prints `Received: 42` and `Received: -17` and exits automatically.

Run the Ubuntu, WSL2, and Docker examples from the distribution folder:

```bash
# Ubuntu or WSL2
sudo bash install-ubuntu.sh
bash run.sh

# Docker
docker build -t rtc-distribution-check:local .
docker run --rm --network bridge rtc-distribution-check:local
```

The examples verified Windows registration and activation for C++, Java, and Lua, and Python RTC data transfer on Windows, WSL2, and Docker. Verify inter-host communication for each distributed system you package.

[Operation manual](operation-manual.md) · [Agent packaging instructions](../agents/en/distribution.md)
