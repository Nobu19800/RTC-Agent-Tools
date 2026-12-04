# Package an approved system for another environment

For packaging requests, use the approved v2 session to identify each OS version, CPU, host, RTC, launch method and NameService. Check redistribution terms for binaries, dependencies and sources and provide installation instructions for items that require separate acquisition.

## Distribution folder

Create a self-contained output directory. Include the approved design JSON, README, host-specific install and lifecycle scripts, rtc.conf, component configuration, models and data, and dependency versions and provenance. Resolve working directories from the script location and expose addresses and installation paths as configuration.

### Native Windows

| RTC language | Include |
| --- | --- |
| C++ | Release executables for the target CPU and redistributable runtime DLLs. Inspect transitive imports with `dumpbin /DEPENDENTS` or equivalent and include dynamically loaded plugins. Document official runtime prerequisites such as the Visual C++ Redistributable. |
| Java | Compiled classes with their package hierarchy or an application JAR, OpenRTM Java and dependency JARs, and a launcher with the classpath. Record the compatible JDK/JRE and CORBA setup. |
| Python | RTC sources and a `requirements.txt` with pinned application dependencies. Document the OpenRTM-aist and omniORBpy installation for the selected Python. |
| Lua | RTC sources, a `.rockspec`, and the Lua runtime and RTM-Lua for the target CPU and Lua ABI. Include Lua modules, native modules and dependent DLLs, runtime IDLs, and license notices. |

The Windows launcher calls the bundled `bin\lua.exe` and sets `LUA_PATH` and `LUA_CPATH` to the packaged `lua\` and `clibs\` directories. The target does not need Lua or LuaRocks installed to launch. Keep the `.rockspec` for dependency metadata and rebuilds. Document acquisition and placement for dependencies that cannot be redistributed.

[Runtime installation](install-runtime.md) · [Java CORBA setup](generation.md#java-rtc-toolchain)

### Ubuntu, WSL2 and Docker

1. Provide `install-ubuntu.sh`. Install available dependencies through signed APT repositories for the target Ubuntu. Obtain the remaining sources with `git clone`, check out verified tags or commits, and build them. Keep build dependencies and installation prefixes consistent with the launch configuration.
2. Run the same installation and build scripts in the Dockerfile build. Include launch scripts and configuration in the image. Use multiple stages when needed. Follow the existing per-container NameService rule for bridge networking.
3. For distributed systems, put each host's installation, lifecycle scripts and configuration in its own `hosts/<host>/` directory. Document the RTC-to-host mapping, registration endpoints, addresses, and connection order. RTCs register with their own host's NameService. Apply the existing Windows/WSL2 shared-service exception where applicable. [Deployment](runtime.md)

## Verify before handing off

Start the packaged scripts from a different working directory and check registration, connections, representative inputs and outputs, shutdown and unregistration. Build Docker from the distribution directory and run without mounting the source workspace. Record tested OS, CPU, RTC languages and results in the README. State the coverage of isolated checks that omit NameService.
