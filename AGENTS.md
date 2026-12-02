# AGENTS.md

This file holds the shared gates and the routing table. Detailed rules live in the linked guides; read only the rows that apply to the task.

## Agent guide language

1. Use the agent-guide language explicitly requested by the user when it is Japanese or English. This choice is independent of the language requested for the response.
2. Otherwise, use the language of the current task request. If it is unclear or neither Japanese nor English, use English.
3. Read the selected language only. Consult the other language only for a detail missing in the selected guide. Open the matching index, [日本語](docs/agents/ja/README.md) or [English](docs/agents/en/README.md). For any link below of the form `docs/agents/<guide>.md`, read `docs/agents/ja/<guide>.md` or `docs/agents/en/<guide>.md` according to that choice. The unqualified links are compatibility entry points.

Keep user-facing output in the requested response language. Update both localized guides when changing a procedure.

When presenting an RTSystemDesigner link, add or replace the `lang` query parameter with `ja` for Japanese or `en` for English, following the response language. Use the server-returned `designerUrl` as the base when available, preserving the host, path, session ID, other parameters, and fragment. Apply this to public and local Designer links.

## Purpose

This repository lets an AI coding agent design and implement systems of RT-Components (RTCs), Hakoniwa assets and ROS 2 nodes from a natural-language description: search the catalogs, select reusable modules, identify missing modules and connections, register one version 2 RTSystemDesigner session, and present the design link. Do not start implementation before the design-completion gate.

Treat the design as complete when the user explicitly says so, for example `設計完了しました`, `設計が完了しました`, `設計完了`, or `この構成で進めてください`. An explicit instruction to skip design review and continue through startup (for example, `設計確認不要・起動まで`) also authorizes proceeding within the stated scope. Resolve material ambiguities first. Hardware operation and GUI control still require their own authorization. Then load the final design as described in [Approved design/workspace](docs/agents/workspace.md#phase-8-on-design-complete-load-the-final-design) and use it as the authoritative implementation input.

When the user wants to author the design in RTSystemDesigner, or asks to load a design they authored there, follow [Designer-first mode](docs/agents/workspace.md#designer-first-mode) instead of generating a proposal.

## Read the applicable instructions before acting

**Shortest path first.** For an acyclic WSL2 RTC-only system with matching CORBA DataPorts and Python for new RTCs, start with the [shortest end-to-end guide](docs/agents/wsl2-rtc-shortest.md). Stop reading the routing table when that guide covers the task.

Use the shortest procedure by default when the task fits its stated scope; it takes precedence over the general rows for the same operations. Follow the detailed procedure when the user requests it or when the shortest procedure does not cover the configuration or a blocker, consulting only the sections needed. All workflow gates and authorization rules still apply. Commands and workspace paths are relative to the repository root unless explicitly stated otherwise.

When the request specifies one or more module technologies, search and check freshness only for the corresponding catalogs. Record which catalogs were skipped and why. If the technology is open, use the search order in [design phase 2](docs/agents/design.md#catalog-search-scope) and expand only for an unmet requirement.

| Work | Required guides |
| --- | --- |
| New system design, catalog search, proposal/session creation | [Services](docs/agents/services.md), [Design workflow](docs/agents/design.md), [Session format](docs/agents/session-format.md), [Catalog formats](catalog/README.md); also [Hakoniwa transport/serializer](docs/agents/hakoniwa-serializer.md) for mixed connections |
| Connect DataPorts whose types differ (custom serializer/deserializer, dedicated `PortService.connect`) | [Design workflow](docs/agents/design.md), [Session format](docs/agents/session-format.md), [Runtime batches](docs/agents/runtime.md) when deploying |
| Design or deploy RTCs that create DataPorts from peer ports, such as ExcelControlpy or OOo Calc | [Dynamic RTC ports](docs/agents/dynamic-rtc-ports.md), [Session format](docs/agents/session-format.md), [Runtime batches](docs/agents/runtime.md) when deploying |
| Select or launch an OpenRTM sample RTC | [OpenRTM sample workflow](docs/agents/openrtm-samples.md), [Runtime batches](docs/agents/runtime.md) when deploying |
| Designer-first mode; load a user-authored Designer export or saved session | [Approved design/workspace](docs/agents/workspace.md#designer-first-mode), [Session format](docs/agents/session-format.md); [Services](docs/agents/services.md) when accessing a session server |
| User confirms design completion; retrieve/revise approved inputs | [Approved design/workspace](docs/agents/workspace.md); also [Session format](docs/agents/session-format.md) when revising the design |
| Profile JSON, RTC.xml, skeleton generation/update, CuiRtcBuilder, service-interface IDL | [Generation](docs/agents/generation.md), [Implementation/build](docs/agents/implementation.md), [Verification](docs/agents/verification.md) |
| Implement/refactor/build RTCs or change interfaces/settings | [Implementation/build](docs/agents/implementation.md), [Verification](docs/agents/verification.md); also the workspace, session-format, generation and runtime guides for affected artifacts |
| Test an acyclic RTC-only system in WSL2 using the Windows shared NameService and direct CORBA DataPorts | [Approved design/workspace](docs/agents/workspace.md), then [Shortest procedure](docs/agents/runtime.md#shortest-wsl2-rtc-procedure). Apply the Generation and Implementation/build rows for new RTCs. For input-blocking samples such as ConsoleIn, see [sample shutdown](docs/agents/openrtm-samples.md#consolein-fifo-shutdown). If requested, use [detailed Phase 13](docs/agents/runtime.md#phase-13-generate-rtc-lifecycle-batch-files) and [Verification](docs/agents/verification.md). |
| User requests static analysis or unit tests for newly implemented C++, Python, or Lua modules | [On-request module checks](docs/agents/module-checks.md) |
| Generate/edit lifecycle batches or launch/process settings; CORBA NameService placement | [Runtime batches](docs/agents/runtime.md), [Implementation/settings rules](docs/agents/implementation.md), [Verification](docs/agents/verification.md) |
| Start/connect/activate/deactivate/stop RTCs, recover failures, inspect logs; stop a monitoring manager | [Runtime batches](docs/agents/runtime.md), [Verification/logs](docs/agents/verification.md) |
| Design, implement, or deploy RTC–Hakoniwa DataPort connections | [Hakoniwa transport/serializer](docs/agents/hakoniwa-serializer.md), [Implementation/build](docs/agents/implementation.md), [Verification](docs/agents/verification.md) |
| Generate/search the XML-derived Hakoniwa asset catalog | [Catalog formats and regeneration](catalog/README.md), [Services](docs/agents/services.md) |
| Search, place, or launch ROS 2 nodes | [ROS 2 workflow](docs/agents/ros2.md), [Catalog formats](catalog/README.md) |
| Connect RTC DataPorts to ROS 2 topics | [ROS2Transport settings](docs/agents/ros2-transport.md) |
| Connect Hakoniwa PDU channels to ROS 2 topics or add a viewer to that system | [Hakoniwa–ROS 2 integration](docs/agents/hakoniwa-ros2.md), [ROS 2 workflow](docs/agents/ros2.md) |
| Install Git, OpenRTM-aist (incl. C++ on WSL2), RTM-Lua, ROS 2 or Hakoniwa | [Runtime installation](docs/agents/install-runtime.md), [Environment checks](docs/agents/environment.md) |
| Prepare/check toolchains, Foundation or viewer dependencies | [Environment checks](docs/agents/environment.md), [Workspace](docs/agents/workspace.md), [Generation](docs/agents/generation.md) |
| Verify GUI/viewer behavior, repeat startup or recover a simulation | [Verification](docs/agents/verification.md), [Runtime](docs/agents/runtime.md), [Implementation](docs/agents/implementation.md) |

## Workflow gates

1. For an agent-designed system, complete design phases 1–7. By default, register the proposal with the public RTSystemDesigner session service. Read the saved session back, confirm it matches the validated proposal, and present the server-returned `designerUrl` with `lang` set to the response language before requesting design approval.
   - If the user requests local Designer or the design contains confidential information, use an available local Designer session. Verify readback and present its Designer link.
   - For a new registration and readback in one command, run `python scripts/validate_session_v2.py <session.json> --register <session-collection-URL> --lang <ja-or-en>`.
   - Present the validated local JSON alone only if the user explicitly requests a file-only handoff or registration or readback verification cannot be completed through an allowed Designer service. In the latter case, explain the specific blocker and link to the validated local JSON.
   - Use version 2 JSON only (`version: 2`, `components`, `edges`; never the legacy `nodes` / `rtcTemplates`). Run `python scripts/validate_session_v2.py <session.json>` before registration and repeat with `--api-base <session-collection-URL>` or `--readback <downloaded.json>` to compare. Follow [design phases 5–7](docs/agents/design.md#phase-7-show-the-design-link-and-stop-implementation). For simple designs with matching readback, a browser check is optional unless layout verification is requested or there is a reason to suspect a rendering problem. When checking in the browser, prefer the DOM or accessibility tree and use Fit View if needed. Capture only if requested or necessary to diagnose a specific display issue. Report any unverified display details. Apply the design approval rule in Purpose before downloading component sources, implementing, or building.
2. Whenever presenting design information, show a component table with every instance's instance name, module name, module kind, and implementation status. For Japanese responses use `既存`, `新規`, and `未確認`. For English responses use `existing`, `new`, and `unverified`.
3. After design approval, load and validate the final design, prepare the workspace, implement and build, and generate the lifecycle batches. For a system construction request, start the system by default after deployment checks pass, verify the available non-GUI outcome, and leave the system running. Follow an explicit build-only, file-only, or no-start instruction. If startup is blocked or requires separate authorization for hardware or GUI operation, report the specific blocker and proceed with independent checks. Stop or restart when requested, when full lifecycle verification is authorized, or when needed to address a real safety issue.
4. Run static analysis and unit tests for new modules only when the user explicitly requests them; a request to build, deploy or run does not trigger them.
5. For user-authorized changes after approval, update the affected design, IDL, profiles, sources, builds, settings and batches consistently. Preserve unrelated edits and do not regenerate over implemented skeletons.
6. Verify the authorized user-visible outcome following [Verification](docs/agents/verification.md). Operate GUIs for verification only when the user explicitly requests it; otherwise complete the non-GUI checks and describe the expected GUI behavior. Report evidence freshness and unverified behavior.

Reuse confirmed catalog, sample, and environment evidence for the same design while its inputs and prerequisites still apply. Recheck volatile prerequisites such as NameService reachability immediately before startup. Collect command status, key settings, and failures first. Read full reports or generated batches when needed to diagnose a specific issue.

## Shared design rules

- When existing modules meet the requirements and only their DataPort types differ, prefer reusing them through a custom serializer/deserializer over generating a replacement RTC ([Design workflow](docs/agents/design.md)).
- Keep design information machine-independent: use named references such as `${WORKSPACE_ROOT}` instead of local absolute paths, and resolve them only in deployment settings ([Session format](docs/agents/session-format.md)).
- Trust information in this order: (1) the final saved session or user-confirmed JSON export; (2) metadata, provenance and connection contracts preserved with it; (3) current `rtc_catalog.json`, `catalog/openrtm_samples_catalog.json`, and the XML-derived `hakoniwa_catalog.json`; (4) the module's source documentation and RTC.xml or Hakoniwa XML; (5) reasoned inference. Label inference clearly and never present it as catalog or repository fact.

## Safety and integrity rules

- Never expose authentication secrets, put secrets into session JSON, or commit API tokens.
- Write Bash scripts as UTF-8 without BOM with LF line endings. From PowerShell, read UTF-8 explicitly and pass a script file to `wsl -d <distro> -e bash <WSL-path>`.
- Public session registration sends the design to an external service. For confidential designs, use [local Designer integration](docs/local-designer.md) and apply the file-only handoff conditions in gate 1.
- Inspect build/install commands before running them and use the dependency sources prescribed in the applicable guide. For CuiRtcBuilder, the documented OpenRTP-aist source or official installation and the version-pinned Maven Central artifacts selected by `prepare_cuirtcbuilder.py` are approved sources. Record the OpenRTP revision or installed version and use the pinned Maven versions. Avoid executing binaries or JARs of unverified provenance.
- Keep third-party RTC sources under `build/existing/` and generated RTC sources under `build/generated/`. Preserve source URLs for traceability.
- Preserve existing components' source and behavior. Obtain the user's explicit approval before any change to an existing component other than a bug fix, including its UI, controls, behavior, ports, and interfaces, whether in the source, a wrapper, or a local copy. Show the proposed change and its effect first. Approval of a design or a request to start or verify a system does not approve an undisclosed component change. Prefer an independent adapter when the approved design calls for adaptation.
- Do not claim an RTC or Hakoniwa asset exists unless `rtc_search.py`, `hakoniwa_search.py` or the catalog confirms it; preserve a Hakoniwa asset's profile scope and source hash. Do not claim compatibility unless the ports/interfaces support the proposed connection.
- Do not overwrite an existing session with POST when the server reports an ID conflict. Do not continue from the initial proposal after the user has edited the final design; retrieve the final session first.
