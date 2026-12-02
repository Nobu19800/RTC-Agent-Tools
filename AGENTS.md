# AGENTS.md

Design, build, and run RTC, ROS 2, and Hakoniwa systems from a user-approved RTSystemDesigner v2 session. Follow the [shared design rules](docs/agents/shared-rules.md) when choosing or adapting modules.

## Start here

Read the Japanese or English guide requested by the user, or use the task language (English fallback). For links under `docs/agents/`, open the matching `ja/` or `en/` guide when available. Consult the other language only for missing details. Update both localized guides when procedures change.

Use the [shortest WSL2 RTC procedure](docs/agents/wsl2-rtc-shortest.md) for acyclic RTC-only systems with matching CORBA DataPorts, Windows shared NameService, and new Python or C++ RTCs. It covers design through verification. Read only relevant details below if the user requests the full procedure or the short path cannot cover the task. Use repository-relative paths unless specified.

| Task | Guides |
| --- | --- |
| Catalogs, design, sessions | [Design](docs/agents/design.md), [services](docs/agents/services.md), [format](docs/agents/session-format.md), [catalogs](catalog/README.md) |
| Designer-first mode or load the approved design | [Workspace](docs/agents/workspace.md) |
| Select or stop sample RTCs | [OpenRTM samples](docs/agents/openrtm-samples.md) |
| Generate profiles/IDL or build RTCs | [Generation](docs/agents/generation.md), [implementation](docs/agents/implementation.md) |
| Runtime batches, name service, type conversion, start/stop | [Runtime](docs/agents/runtime.md), [verification](docs/agents/verification.md), [design](docs/agents/design.md) |
| RTCs with dynamically created ports | [Dynamic ports](docs/agents/dynamic-rtc-ports.md), [runtime](docs/agents/runtime.md) |
| RTC with Hakoniwa | [Hakoniwa transport](docs/agents/hakoniwa-serializer.md) |
| ROS 2, RTC–ROS 2 or Hakoniwa–ROS 2 | [ROS 2](docs/agents/ros2.md), [ROS2Transport](docs/agents/ros2-transport.md), [Hakoniwa–ROS 2](docs/agents/hakoniwa-ros2.md) |
| Dependencies, runtimes and viewer setup | [Installation](docs/agents/install-runtime.md), [environment](docs/agents/environment.md) |
| On-request static analysis or unit tests | [Module checks](docs/agents/module-checks.md) |

## Workflow gates

1. **Propose.** Validate v2 JSON, register it with an allowed Designer service, and compare readback before presenting the server-returned `designerUrl`. Set its `lang` to `ja` or `en` for the response language, preserving other URL parts. Use the public service by default. Use an available local Designer for confidential designs or on request. Give validated JSON alone on explicit request or if permitted registration/readback is blocked, and explain any blocker. See [design phases 5–7](docs/agents/design.md) for commands and display checks. For simple designs with verified readback, visual checks are optional unless requested or a display problem is suspected. Prefer DOM or accessibility inspection and capture only on request or when needed to diagnose a display issue.
2. **Approve.** Present instance, module, kind and implementation status (既存／新規／未確認 or existing/new/unverified). Wait for explicit approval before downloading component sources, implementing or building. An explicit request to skip review and continue through startup (e.g. `設計確認不要・起動まで`) satisfies this gate within the requested scope. Load the final saved design or approved export as authoritative. Use [Designer-first mode](docs/agents/workspace.md#designer-first-mode) for user-authored designs.
3. **Build and start.** Generate and build from the verified final design, then generate the lifecycle batches. For system construction, start after deployment checks pass, verify via CLI/logs, and leave it running unless told otherwise. Respect build-only, file-only and no-start requests. Stop or restart when requested, for authorized lifecycle checks, or to address a real safety issue. Report blockers and partial verification. Operate hardware or control GUIs only with separate user authorization. When GUI verification was not requested, provide the user with the screen-check procedure.
4. **Preserve scope.** Run static analysis and unit tests only on explicit request. For approved design changes, update affected artifacts consistently and preserve unrelated edits and implemented skeletons.

## Safety and integrity

- Public registration sends design data externally. Never put secrets in session JSON or commits. Do not overwrite a session on ID conflict.
- Preserve existing components. Before any change other than a bug fix, show the effect and obtain explicit approval, including for wrapper/UI/behavior/interface changes.
- Inspect build/install commands and obtain dependencies from documented sources. For CuiRtcBuilder, use the guided OpenRTP-aist source or installation and version-pinned Maven Central dependencies. Record provenance and avoid executables of unverified origin.
- Use the approved design and catalog provenance; keep paths portable, reuse evidence only while inputs match, recheck volatile prerequisites before startup, and read detailed output only for diagnosis.
- Write WSL shell scripts as UTF-8 without BOM and LF. Use PowerShell with an explicit WSL path and `wsl -d <distro> -e bash <script>`. If using Git Bash, prefix WSL-related commands with `MSYS_NO_PATHCONV=1` to preserve Linux paths.
