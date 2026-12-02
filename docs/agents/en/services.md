# Repository tools and services

Part of the mandatory repository instructions linked from [AGENTS.md](../../../AGENTS.md).
Read before catalog searches, session-server access, or RTSystemDesigner link creation.

Apply the catalog scope in [design phase 2](design.md#catalog-search-scope) to searches and freshness checks.
All command examples and workspace paths are relative to the repository root unless explicitly stated otherwise.

## Repository tools and external services

### RTC search tool

Use the repository's `rtc_search.py` to search RTC metadata.

Typical usage:

```bash
python rtc_search.py catalog/rtc_catalog.json camera --brief
python rtc_search.py catalog/rtc_catalog.json "object detection" --brief
python rtc_search.py catalog/rtc_catalog.json robot --brief
python rtc_search.py catalog/rtc_catalog.json --all --brief
python rtc_search.py catalog/openrtm_samples_catalog.json "ConsoleIn Python" --brief
```

`rtc_search.py` supports searching component metadata, descriptions, DataPorts, ServicePorts, RTC.xml URLs, repository URLs, and related fields.

Searches use local catalog data by default (`--offline`). If a shortlisted module needs missing XML details, use a focused query with `--fetch-xml`. Remote XML does not participate in deciding which entries match the query.

Do not replace catalog searches with guesses when a potentially reusable RTC may exist.

### Hakoniwa asset catalog

When Hakoniwa is in scope, search this XML-derived local catalog:

```bash
python hakoniwa_search.py catalog/hakoniwa_catalog.json --all
python hakoniwa_search.py catalog/hakoniwa_catalog.json HakoDroneCmdMove --json
```

Read [catalog/README.md](../../../catalog/README.md) for its source, fields and regeneration/check commands. Entries are in `assets`, with `moduleKind:hakoniwa`; do not treat them as RTCs or pass them to RTC Builder. This catalog contains four integration profiles derived from the supplied Business Pack XML, not every Hakoniwa product capability. Preserve source hashes, channel capacities, semantics and conformance limitations. The RTC catalog refresh below does not refresh or replace this file.

Before using the asset catalog for design, run `python scripts/build_hakoniwa_catalog.py --check`. Regenerate from the XML if changed. If the source checkout is unavailable, state that freshness is unverified and preserve the saved source identity/hash while making a provisional proposal. Use `--all` for asset coverage when focused terms miss. Use the required [custom interface and serializer](hakoniwa-serializer.md) for RTC/Hakoniwa DataPort edges.

### RTC catalog

```bash
python scripts/refresh_rtc_catalog.py
```

When RTCs are in scope, check freshness once per design task. The helper uses the saved ETag when it matches the local catalog. HTTP 304 reuses the local file. If the check fails, report unverified freshness and use the existing catalog if available.

### Temporary session server

Base URL:

```text
https://rt-session-server.rtsystem-designer-web.workers.dev
```

Create a session:

```text
POST /api/sessions
```

Get a session:

```text
GET /api/sessions/:id
```

Update is performed by RTSystemDesigner:

```text
PUT /api/sessions/:id
```

### RTSystemDesigner

Designer URL:

```text
https://nobu19800.github.io/RTSystemDesigner/
```

A designed session is opened with:

```text
https://nobu19800.github.io/RTSystemDesigner/?session=<SESSION_ID>&lang=en
```

The session server may also return `designerUrl`. If it does, use it as the base and set the language as required by AGENTS.md.

### Local integration testing

When the user asks to use the local test environment, use the loopback session API for both the proposal upload and final session retrieval. Follow the [local test setup](../../local-designer.md) and use the `designerUrl` returned by the local server. Keep that server running throughout the review.

---

For a new public session, append at least 12 hex digits from a UUID to a short descriptive ID. If registration returns HTTP 409, assign a fresh suffix in the JSON, revalidate, and retry creation without changing the existing session.

When correcting a deployment target or replacing another proposal, register and read back the replacement. Present the new Designer link and report the superseded session ID. Delete only after a separate user instruction and confirmation that deletion is permitted.
