# AGENTS.md

Design, build, and run RTC, ROS 2, and Hakoniwa systems from a user-approved RTSystemDesigner v2 session. Follow the [shared design rules](docs/agents/shared-rules.md) when choosing or adapting modules.

## Start here

Determine where each module process will run before choosing tools, checking the environment, or selecting catalog launch definitions. Interpret an unqualified “Windows” as **Windows native**. Use WSL2 only when the user specifies or agrees to it. If the target is ambiguous and changes the procedure, confirm it before proceeding. The current shell, the presence of WSL2, and the NameService host do not determine where an RTC runs.

Read the Japanese or English guide requested by the user, or use the task language (English fallback). For links under `docs/agents/`, open the matching `ja/` or `en/` guide when available. Consult the other language only for missing details. Update both localized guides when procedures change.

Choose **one entry for the approved execution platform**. The shortest paths cover single-target, acyclic RTC systems with matching CORBA DataPorts. Read only the applicable detailed sections when needed. Commands use repository-relative paths.

Apply the [simulator selection order](docs/agents/design.md#catalog-search-scope) to every system design that requires choosing a physical simulator. Follow any simulator or stack the user explicitly specifies.

| RTC execution target | Entry and preflight | Supported tools |
| --- | --- | --- |
| Windows native | [Windows shortest guide](docs/agents/windows-rtc-shortest.md) · `preflight_environment.py --windows-rtc-system` | `make_session.py --platform windows`, `generate_session_rtcs.py`, `generate_runtime_batches.py --platform windows` for local RTCs |
| Windows native with Lua RTCs | [RTM-Lua installation](docs/agents/install-runtime.md#rtm-lua-installation) and [Windows Lua deployment](docs/agents/runtime.md#windows-lua-rtc-deployment) after design approval · `preflight_environment.py --windows-rtc-system --rtm-lua-dir <path>` | Assemble Lua designs with `make_session.py --platform windows`. Implement Lua by hand from the [examples](examples/lua-rtc-checks). Generate Windows batches with fixed Lua ports and checked C++/Lua connector fallback. |
| Windows native with Java RTCs | [Java generation](docs/agents/generation.md#windows-java-rtc-generation) · [Java deployment](docs/agents/runtime.md#windows-java-rtc-deployment) · `preflight_environment.py --windows-rtc-system --java <builder-java.exe> --runtime-java <runtime-java.exe>` | Use `make_session.py --platform windows --language Java` and CuiRtcBuilder. Generate with `generate_runtime_batches.py --platform windows`, binding `RUNTIME_JAVA_EXE` and `OPENRTM_JAVA_CLASSPATH`. Leave `-f` out of deployment arguments. |
| WSL2, NameService hosted on Windows | [WSL2 shortest guide](docs/agents/wsl2-rtc-shortest.md) · `preflight_environment.py --wsl2-rtc-system` | WSL2 `make_session.py`, `generate_session_rtcs.py`, and the WSL2 batch generator |
| WSL2 with Java RTCs | [WSL2 Java generation and deployment](docs/agents/runtime.md#wsl2-java-rtc-deployment) | Assemble with `make_session.py --platform wsl2 --language Java`. Generate the Java profile and RTC.xml, run CuiRtcBuilder, then build and deploy in WSL2. |
| WSL2 with Lua RTCs | [WSL2 Lua deployment](docs/agents/runtime.md#wsl2-lua-rtc-deployment) · [RTM-Lua installation](docs/agents/install-runtime.md#rtm-lua-installation) after approval | `make_session.py --platform wsl2` for design. Implement Lua RTCs manually, then verify fixed endpoints, mixed connectors and shared NameService reachability. |
| Native Linux, Docker or multiple hosts | [Installation and deployment](docs/agents/runtime.md#phase-13-generate-rtc-lifecycle-batch-files) | Use platform-specific installation and runtime commands. Linux supports `generate_session_rtcs.py` with Builder. These targets use configuration-specific lifecycle commands. |

| Task | Guides |
| --- | --- |
| Catalogs, design, sessions | [Design](docs/agents/design.md), [services](docs/agents/services.md), [format](docs/agents/session-format.md), [catalogs](catalog/README.md) |
| Designer-first mode or load the approved design | [Workspace](docs/agents/workspace.md) |
| Use RTM_Tutorial workshop examples | [JA](docs/agents/ja/rtm-tutorial.md), [EN](docs/agents/en/rtm-tutorial.md) |
| Select or stop sample RTCs | [OpenRTM samples](docs/agents/openrtm-samples.md) |
| Install Processing or generate a Processing RTC | [日本語](docs/agents/ja/processing-rtc.md) · [English](docs/agents/en/processing-rtc.md) |
| Generate profiles/IDL or build RTCs | [Generation](docs/agents/generation.md), [implementation](docs/agents/implementation.md) |
| Package a system for another environment | [JA](docs/agents/ja/distribution.md), [EN](docs/agents/en/distribution.md) |
| Runtime batches, name service, type conversion, start/stop | [Runtime](docs/agents/runtime.md), [verification](docs/agents/verification.md), [design](docs/agents/design.md) |
| RTCs with dynamically created ports | [Dynamic ports](docs/agents/dynamic-rtc-ports.md), [runtime](docs/agents/runtime.md) |
| Choreonoid simulation with OpenRTM (Windows, WSL2, Ubuntu) | [Japanese](docs/agents/ja/choreonoid.md), [English](docs/agents/en/choreonoid.md). Use both OpenRTM plugins and launch the Python simulator I/O RTC as a PyRTC item inside Choreonoid. On Windows, try the workshop bundle and its native example project first. |
| RTC with Hakoniwa | [Hakoniwa transport](docs/agents/hakoniwa-serializer.md) |
| ROS 2, RTC–ROS 2 or Hakoniwa–ROS 2 | [ROS 2](docs/agents/ros2.md), [ROS2Transport](docs/agents/ros2-transport.md), [Hakoniwa–ROS 2](docs/agents/hakoniwa-ros2.md) |
| Dependencies, runtimes and viewer setup | [Installation](docs/agents/install-runtime.md), [environment](docs/agents/environment.md) |
| On-request static analysis or unit tests | [Module checks](docs/agents/module-checks.md) |

`make_session.py --platform windows` selects native launch definitions. Use `generate_runtime_batches.py --platform windows` for supported local Windows v2 systems. It dispatches to `generate_windows_runtime.py`. Without a platform flag the v2 workflow targets WSL2. The separate `--legacy` option targets a historical configuration.

For Java RTCs, check the execution environment first. Reuse the installed Java 17+ JDK/JRE with the [external CORBA setup](docs/agents/generation.md#java-rtc-toolchain). If only older Java is available, reuse or install CORBA-enabled Java 8 for the RTC. Use a JDK for compilation and a compatible JRE or JDK for launch. CuiRtcBuilder defaults to JDK 11+. For a JDK 8-only environment, use the documented `--java8` mode with Java 8-compatible OpenRTP plug-ins.

## Workflow gates

1. **Propose.** Validate v2 JSON, register it with an allowed Designer service, and compare readback before presenting the server-returned `designerUrl`. Set its `lang` to `ja` or `en` for the response language, preserving other URL parts. Before sending JSON to the public service, obtain user authorization for that destination unless the request already grants it. If approval review rejects the upload, report the action and reason and use an authorized local or file handoff where available. Request design approval only after registration and verified readback, or after the authorized local or file handoff. Use an available local Designer for confidential designs or on request. Give validated JSON alone on explicit request or if permitted registration/readback is blocked, and explain any blocker. See [design phases 5–7](docs/agents/design.md) for commands and display checks. For simple designs with verified readback, visual checks are optional unless requested or a display problem is suspected. Prefer DOM or accessibility inspection and capture only on request or when needed to diagnose a display issue.
2. **Approve.** Present instance, module, kind, implementation status (既存／新規／未確認 or existing/new/unverified), deployment host, and execution platform for every component in the approval table. If the default Windows NameService is unavailable, identify its listener and check whether it can be reused. Before switching endpoints, explain that RTSystemEditor and other clients using `localhost:2809` must be given the new address to see the RTCs, and obtain approval for the change. Wait for explicit approval before downloading component sources, implementing or building. For Windows ConsoleIn, confirm whether the user wants a visible manual input window or a file-based check if their intended input mode is unclear. An explicit request to skip review and continue through startup (e.g. `設計確認不要・起動まで`) satisfies this gate within the requested scope. Load the final saved design or approved export as authoritative. Use [Designer-first mode](docs/agents/workspace.md#designer-first-mode) for user-authored designs.
3. **Build and start.** Build for the execution targets in the verified final design and prepare their lifecycle commands. Confirm any platform change with the user first. For system construction, start after deployment checks pass, verify via CLI/logs, and leave it running unless told otherwise. Respect build-only, file-only and no-start requests. Stop or restart when requested, for authorized lifecycle checks, or to address a real safety issue. Report blockers and partial verification. Operate hardware or control GUIs only with separate user authorization. When GUI verification was not requested, provide the user with the screen-check procedure.
4. **Preserve scope.** Run static analysis and unit tests only on explicit request. For approved design changes, update affected artifacts consistently and preserve unrelated edits and implemented skeletons.

## Safety and integrity

- Register RTCs with the deployment NameService by default, including interactive demos. Verify the expected names from the client side. An explicitly isolated check may run without registration.
- For an isolated Windows NameService, stop the RTCs first and verify unregistration. Stop the NameService only if this deployment started it and the recorded process identity and listener agree. See [dedicated NameService](docs/agents/runtime.md#windows-dedicated-nameservice).

- Public registration sends design data externally. Never put secrets in session JSON or commits. Do not overwrite a session on ID conflict. For a replacement proposal, verify and present the new link and report any superseded session ID; leave its deletion to a separate authorized action.
- Preserve existing components. Before any change other than a bug fix, show the effect and obtain explicit approval, including for wrapper/UI/behavior/interface changes.
- Keep new RTCs independent of ROS 2 and Hakoniwa by default. Use typed RTC DataPorts, the corresponding ROS 2 or Hakoniwa communication interface, and serializers and deserializers for the required data types and directions. If a matching serializer or deserializer is unavailable, implement it separately from the RTC and verify the connection through the communication interface. Allow direct ROS 2 or Hakoniwa dependencies in a new RTC only when the required behavior cannot be implemented through the communication interface and type conversion. Explain the limitation in the design proposal before approval. When verifying the implementation, check the RTC source and build dependencies as well as the deployed connection path.
- Inspect build/install commands and obtain dependencies from documented sources. For CuiRtcBuilder, use the guided OpenRTP-aist source or installation and version-pinned Maven Central dependencies. Record provenance and avoid executables of unverified origin.
- Use the approved design and catalog provenance; keep paths portable, reuse evidence only while inputs match, recheck volatile prerequisites before startup, and read detailed output only for diagnosis.
- Use the permitted network path from the first Designer request when a restriction is known. Keep registration and readback checks. Repeat a failure only after the cause or route changes. For long commands, collect exit status, elapsed time and log paths before reading details.
- When Codex connects to a local Designer session API hosted on Windows, run registration and readback from Windows with network access permitted. Use that route from the first request, even when the RTCs run in WSL2. Obtain any required tool approval before connecting.
- Write WSL shell scripts as UTF-8 without BOM and LF. Use PowerShell with an explicit WSL path and `wsl -d <distro> -e bash <script>`. If using Git Bash, prefix WSL-related commands with `MSYS_NO_PATHCONV=1` to preserve Linux paths.
