# System design workflow

Part of the mandatory repository instructions linked from [AGENTS.md](../../../AGENTS.md).
Read with [services.md](services.md) and [session-format.md](session-format.md) before starting a new system design. Phase 4 is defined in session-format.md; follow phases in numeric order.
All command examples and workspace paths are relative to the repository root unless explicitly stated otherwise.

For ROS 2 catalog selection and v2 placement, use [the ROS 2 workflow](ros2.md). Apply the same design approval gate before runtime.

## Required workflow

### Phase 1: Understand the user's requested system

When the user gives a natural-language description of a system, determine the execution platform and deployment host for each module before selecting a procedure or a catalog launch definition. An unqualified Windows target means Windows native. Use WSL2 only when requested or agreed. Confirm material ambiguities about targets. Put the host in `data.deployment.host`, and record the execution platform in the proposal and approval table so labels such as `localhost` are unambiguous.

Then:

1. Identify the system's major functions.
2. Break the system into candidate module responsibilities, considering RTCs, Hakoniwa assets, and ROS 2 nodes.
3. Identify required input/output data and control flows.
4. Identify external hardware, sensors, actuators, and software dependencies.
5. Reuse suitable module boundaries; a function may belong to an existing RTC or Hakoniwa asset. Do not require one new RTC per function or replace a suitable simulation asset with a generated RTC by default.
6. Do not start coding RTCs, assets or transport plugins yet.

Create a short internal list such as:

```text
Required capabilities
- acquire camera/depth data
- detect target object
- determine manipulation action
- control robot arm
```

Use this list only as a search and design aid.

---

<a id="catalog-search-scope"></a>

## Phase 2: Refresh/check and search the relevant catalogs

When the request specifies one or more module technologies, search and check freshness only for the corresponding catalogs. Record which catalogs were skipped and why. If the technology is open, start with the best fit for the required capability. Expand when a requirement remains unmet, and record the reason.

- For RTCs, check the general catalog once per task with the conditional refresh in [Services](services.md). Search it and `catalog/openrtm_samples_catalog.json` using `rtc_search.py`. Prefer the sample entry when the installed sample matches the component name and implementation language.
- For Hakoniwa, check the asset catalog against its XML using `python scripts/build_hakoniwa_catalog.py --check` and search with `hakoniwa_search.py`. If the XML changed, regenerate and repeat the check. If the source is unavailable, retain the recorded source/hash and report that freshness is unverified. Use `--all` if a focused search finds no match.
- For ROS 2, follow the [ROS 2 catalog workflow](ros2.md) and use `python scripts/ros2_system.py search`.

| Request clues | Search first |
| --- | --- |
| GUI joystick, graphical RTC, or an OpenRTM sample | RTC and OpenRTM samples |
| Physics simulator without a named stack | RTC and OpenRTM samples. Apply the order below. |
| ROS topics, messages, or packages | ROS 2 |
| No useful clue | Start with the capability that constrains the design most. Expand if the first catalog cannot cover it. |

GUI alone does not identify middleware. An explicit technology choice overrides these hints. Use focused searches and combine the selected modules in one design.

Apply the following order to every system design that requires choosing a physics simulator. Follow any simulator or stack the user explicitly specifies.

1. An existing OpenRTM-compatible physics simulator other than Choreonoid, such as [RaspberryPiMouseSimulator](rtm-tutorial.md#start-and-stop-raspberrypimousesimulator) for a mobile robot.
2. An existing Choreonoid configuration.
3. An existing Hakoniwa-compatible simulator.
4. An existing ROS 2-compatible simulator.
5. Develop a new simulator.

Select the first suitable category based on the execution environment, required physics behavior, and control inputs and outputs. Consider existing candidates whose ports can be connected through type conversion. Skip Choreonoid when a suitable simulator exists in the higher category. When moving down the order, record the specific reason an earlier option could not meet the requirements.

Use multiple focused searches when useful. For example:

```bash
python rtc_search.py catalog/rtc_catalog.json camera --json
python rtc_search.py catalog/rtc_catalog.json "point cloud" --json
python rtc_search.py catalog/rtc_catalog.json "object detection" --json
python rtc_search.py catalog/rtc_catalog.json arm --json
python rtc_search.py catalog/rtc_catalog.json controller --json
python hakoniwa_search.py catalog/hakoniwa_catalog.json controller --json
python hakoniwa_search.py catalog/hakoniwa_catalog.json Drone --json
python hakoniwa_search.py catalog/hakoniwa_catalog.json --all --json
```

Do not select an RTC only because its name looks relevant.

For each candidate, inspect at least:

- `componentName`
- `description`
- `dataPorts`
- `servicePorts`
- `repositoryUrl`
- `directoryUrl`
- `rtcXmlUrl`
- `rawRtcXmlUrl` when present

For each Hakoniwa candidate, inspect `catalogId`, `moduleId`, `moduleKind`, `source`, `ports`, `ioVariables`, `properties`, `executable`, `requirements`, `constraints`, `catalogReferences`, `profile` and `evidence`. Carry its actual ports and source identity into the design. Its referenced Business Pack component ID is not the asset profile's own catalog ID. Preserve original XML directions, shared request/response channels and the WebSocket/PDU distinction.

Check connection compatibility by endpoint kinds.

For RTC-to-RTC DataPorts with different types, prefer reusing both existing RTCs through a custom serializer and deserializer when they meet the functional requirements. Preserve the original port types and source. Document the endpoints, field semantics and units, ranges, invalid-value handling, wire format, shared `dataport.marshaling_type`, and plugin loading. Confirm that the selected OpenRTM-aist implementations support the typed connection, then verify converted data after design approval. Treat unresolved semantics or unsupported negotiation as a design blocker.

- Register the serializer for the original OutPort type and the deserializer for the original InPort type under the same identifier. Load each plugin through `manager.modules.preload` in its manager's `rtc.conf` before the RTC creates its DataPorts. For CDR, record the wire IDL type and byte order, and define how timestamps are preserved or converted.
- Verify direction, IDL repository ID, and `dataport.marshaling_types` on both live port profiles. If the `rtcon` client rejects the different types, call `PortService.connect` for the approved edge with explicit connector properties after checking both profiles. Check the properties of an existing connection before reusing it and avoid duplicate connectors.
- Confirm received values using the actual language and OpenRTM-aist version combination. For control data, check normal, boundary, and invalid inputs. Check whether releasing input stops motion and whether the receiver retains the last command after a disconnect. Measure output velocity after a zero command and the time until motion stops separately.

For asset-to-asset PDUs, check exact message type, robot, channel, capacity, layout and semantics. For RTC-to-asset or asset-to-RTC DataPorts, require the OpenRTM-aist custom Hakoniwa interface and a serializer mapping the typed RTC value to/from the asset PDU. The RTC and PDU type names can differ only with that explicit mapping; follow [hakoniwa-serializer.md](hakoniwa-serializer.md). Do not select a serializer solely because it mentions the same message name.

For ServicePorts, check service interface name, interface type, and Consumer/Provider direction.

After searching the catalogs in scope, define any missing RTCs. Record missing asset capabilities or serializers explicitly as planned or unresolved work. Require catalog or source evidence before identifying a replacement RTC as existing.

Never invent an existing repository or claim that a generated RTC already exists.

---

## Phase 3: Select modules and define missing implementations

First distinguish RTCs from Hakoniwa assets using `components[].data.moduleKind` as specified in [session-format.md](session-format.md). Classify every RTC's source as either:

```text
existing
```

or:

```text
generated
```

Select Hakoniwa instances from the `assets` catalog separately, with `moduleKind:hakoniwa`. Preserve `catalogId`, `moduleId`, XML path/hash, actual PDU port metadata and deployment requirements in the session or a companion provenance record if extensions do not survive the Designer round trip. Do not use RTC skeleton/build procedures for these modules. Use a single `components` array and `edges` array for the complete selected system.

For each mixed edge, prepare a connection contract as specified in the transport guide. Record the custom interface, serializer, binary format, endpoint types, robot/channel/capacity, mapping semantics, runtime ownership and validation status. Reuse a supported plugin/serializer; when new implementation is needed, describe it in the RTC's `implementation` fields and connection contract, to be implemented after design approval. Do not invent Designer transport fields or silently label planned bindings as executable.

For existing RTCs, preserve catalog provenance whenever available, including:

- catalog ID
- repository URL
- directory URL
- RTC.xml URL
- component name
- port definitions

For newly required RTCs, create enough metadata for RTSystemDesigner and later Codex implementation.

Each generated RTC must define:

- name
- description
- ports
- configuration parameters when needed
- deployment placeholders
- rtc.conf placeholders
- AI implementation specification

The AI implementation specification must have four fields:

```json
{
  "summary": "",
  "requirements": "",
  "constraints": "",
  "notes": ""
}
```

Use these fields as follows:

- `summary`: concise responsibility of the RTC.
- `requirements`: behavior that must be implemented.
- `constraints`: interface, compatibility, library, generated-code, hardware, or architectural constraints.
- `notes`: unresolved details, assumptions to verify, or useful implementation guidance.

Do not fabricate undocumented semantics for an existing RTC's payload.

For example, if the catalog only states that a port is `RTC::TimedDoubleSeq`, do not assume the meaning or order of each array element. Record that the implementation or documentation must be checked.

---

## Phase 5: Validate the generated JSON

Before uploading:

Check the v2 JSON mechanically against the [session format](session-format.md), including required fields, value types and ranges, unique identifiers, and reference integrity. Also compare the actual values with the selected modules and intended design, including names, placement, ports, and connections. A value can have the expected type and still belong to the wrong field.

1. Parse the JSON locally.
2. Confirm the root is an object.
3. Confirm `name` is a string.
4. Confirm `description` is a string.
5. Confirm `version` is numeric `2`, `id` is a nonempty string, and `components` and `edges` are arrays. Do not require legacy `rtcTemplates` or `nodes`.
6. Confirm component and edge IDs are unique; each component has `type: "rtc"`, numeric position coordinates, and `data.moduleKind` equal to `rtc`, `hakoniwa`, or `ros2`. Check the common metadata fields in the session-format guide.
7. Confirm every edge references existing component IDs.
8. Confirm port IDs are unique within each component and every edge handle refers to a port on the corresponding component.
9. Confirm each DataPort connection is output-to-input with `connectionType: "data"`. For RTC-only edges require matching types or an explicit converter; for mixed edges require the custom interface/serializer contract, including an explicit conversion if endpoint type names differ. Preserve integer PDU `channelId` values and asset robot/capacity metadata without inventing them for WebSocket ports. Flag unresolved mappings separately from structural validity and block their runtime execution.
10. Confirm every component has all four `implementation` string fields.
11. Confirm both RTC and Hakoniwa provenance is preserved when available, including asset catalog IDs and XML hashes. Missing source classification is unresolved, not evidence that a module is generated. Confirm every RTC/Hakoniwa DataPort edge has a connection contract with `dataport.interface_type:hakoniwa` and an implemented or explicitly planned serializer. Keep format validation separate from implementation and runtime readiness.

12. Apply the portable-path checks in [session-format.md](session-format.md): use named references or explicitly based relative paths instead of machine-specific local absolute paths, including paths embedded in arguments, environment and implementation notes. Document reference meanings and hosts; keep actual bindings in separate deployment settings. Record the reason for any permitted concrete-path exception. Unresolved deployment bindings do not by themselves invalidate a reviewable design, but must block affected execution.

If validation fails, fix the JSON before uploading.

---

## Phase 6: Upload the proposal to the temporary session server

Before sending JSON to the public service, obtain authorization for the data and destination unless the user already requested public registration. If automated review blocks the upload, report the action and reason and use an authorized local or file handoff. The order is public transmission authorization, registration and readback, then design approval. If the user asks for local Designer or the design contains confidential information, use an available local Designer session. Use a file-only handoff only when explicitly requested or when registration or readback verification cannot be completed through an allowed service. In the latter case, report the specific blocker and link to the validated local JSON.

For a local test, use [the local session client](../../local-designer.md) to upload the proposal and use its returned `designerUrl` in phase 7.

When Codex connects to a local session API hosted on Windows, run registration and readback from Windows with network access permitted from the first request. Use the same route when the RTCs run in WSL2. Obtain any required tool approval before connecting.

Upload the generated session JSON to:

```text
https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions
```

Example:

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  --data-binary "@work/session-proposal.json" \
  "https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions"
```

If the server requires an authentication header in the current deployment, obtain it only from the environment or user-provided secure configuration. Never hard-code secrets in `AGENTS.md`, source files, generated JSON, logs, or chat output.

Parse the response and retain:

- `sessionId`
- `designerUrl`, if returned
- session API URL, if returned

Save the current session ID locally for the follow-up step. A suitable file is:

```text
work/current_session_id.txt
```

The file should contain only the current session ID.

Read the same session ID back from the API on the server used for registration. Compare the returned design contents with the validated local JSON, including names, placement, ports, and connection endpoints. Resolve any discrepancy before presenting the link.

Do not commit temporary session files or secrets unless the user explicitly requests it.

---

## Phase 7: Show the design link and stop implementation

After successful readback, present the server-returned `designerUrl` with `lang` set to the response language before requesting design approval. If the server omits the URL, construct it from the verified session ID and the Designer corresponding to the registration server.

Before presenting the design, open the exact URL the user will receive in RTSystemDesigner. Verify that every component renders with its intended name and placement and that connections are drawn between the intended ports. If rendering cannot be checked, state which checks were completed and which aspects of the display remain unverified. Present the link and apply phases 5–7 again for any revised design.

Use `python scripts/validate_session_v2.py <session.json>` before registration and use the same command with `--api-base <collection-URL>` or `--readback <downloaded.json>` after registration. For a simple design with matching readback, the browser check is optional unless visual verification was requested or a display problem is suspected. Prefer DOM or accessibility checks, using Fit View when needed. Capture only when requested or needed to diagnose a specific display issue. Report unverified rendering details.

Show a Markdown table with one row per instantiated component. Use the same table when presenting a revised design or a design loaded from RTSystemDesigner. Read the rows from the actual design's `components` array and verify the implementation status from the design or its provenance.

| Instance name | Module name | Kind | Implementation status |
| --- | --- | --- | --- |
| ConsoleIn0 | ConsoleIn | RTC | existing |
| DoubleValue0 | DoubleValue | RTC | new |

Use `existing`, `new`, and `unverified` in English, and `既存`, `新規`, and `未確認` in Japanese. Apply these labels to RTCs, Hakoniwa assets, and ROS 2 nodes. A newly placed instance of an existing implementation counts as reuse.

Prefer:

```text
<designerUrl returned by the server, with lang=en>
```

Otherwise construct:

```text
https://nobu19800.github.io/RTSystemDesigner/?session=<SESSION_ID>&lang=en
```

At this point, wait for approval before downloading module repositories, implementing, or building unless the user has already explicitly waived design review as described in AGENTS.md.

Ask the user to review and edit:

- selected RTCs and Hakoniwa assets
- module connections and mixed-edge serializer mappings
- Deployment settings
- Configuration settings
- Implementation instructions

Wait for design approval unless the user already explicitly waived design review as described in AGENTS.md.

The expected transition phrase is a message such as:

```text
設計完了しました
```

Do not infer design completion merely because the user asks a question about the diagram.

---

## Expected user interaction example

User:

```text
カメラ画像から物体を検出し、色によってロボットアームの動作を変更するシステムを作りたい
```

Agent:

1. Download the current RTC catalog.
2. Follow phase 2 to check and search the catalogs in scope, and record any skipped catalogs.
3. Select suitable reusable RTCs and/or Hakoniwa assets.
4. Define missing RTCs and planned custom-interface/serializer mappings for mixed connections.
5. Generate `work/session-proposal.json`.
6. Upload it to the temporary session server.
7. Return the RTSystemDesigner link.
8. Stop and wait.

User edits the design in RTSystemDesigner.

User:

```text
設計完了しました
```

Agent:

1. GET the final session JSON.
2. Save it as `work/final-session.json`.
3. Copy it to `build/system/final-session.json`.
4. Determine modules actually instantiated in the final design by `moduleKind`, preserving their provenance and mixed-connection contracts.
5. Clone existing RTC repositories into `build/existing/`.
6. Create generated RTC workspaces under `build/generated/`.
7. Export each used generated RTC's definition JSON in the `rtc_sample.json` format, convert it to `RTC.xml` with `json_to_rtc_xml.py`, and generate skeleton code with [CuiRtcBuilder](generation.md).
8. Use final Implementation fields and connections to continue implementation and build preparation. Prepare selected Hakoniwa assets through their own documented deployment, and implement/load the custom interface and required serializers for mixed edges; do not generate RTC skeletons for assets.
9. Generate the five lifecycle batch files and runtime usage instructions from the final design, and report their verification status.

---

## Completion criteria for the design phase

The design phase is complete only when all of the following are true:

- freshness was checked for the catalogs in scope wherever a check was available, and unverified freshness was reported,
- the catalogs in scope were searched, suitable modules were selected, and any skipped catalogs and reasons were recorded,
- missing RTCs were explicitly marked as generated,
- proposed ports and connections were represented in JSON,
- every mixed edge specifies the custom Hakoniwa interface and serializer contract, with unresolved implementation clearly identified,
- the v2 JSON passed mechanical validation and matched the intended design before registration,
- when a session server was used, API readback matched the validated JSON,
- the design was checked for correct rendering, or the completed checks and unverified display items were reported,
- the user received the RTSystemDesigner link or the local JSON file,
- the agent is waiting for approval or the user has already explicitly waived design review.
