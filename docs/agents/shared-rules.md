# Shared design and execution rules

Reuse confirmed catalog, sample, and environment evidence for the same design while its inputs and prerequisites still apply. Recheck volatile prerequisites such as NameService reachability immediately before startup. Collect command status, key settings, and failures first. Read full reports or generated batches when needed to diagnose a specific issue.

## Shared design rules

- Search and check freshness for the catalogs matching the requested technologies. Record which catalogs were skipped and why. If the technology is open, follow [design phase 2](design.md#catalog-search-scope) and expand the search only for unmet requirements.
- When existing modules meet the requirements and only their DataPort types differ, prefer reusing them through a custom serializer/deserializer over generating a replacement RTC ([Design workflow](design.md)).
- Keep design information machine-independent: use named references such as `${WORKSPACE_ROOT}` instead of local absolute paths, and resolve them only in deployment settings ([Session format](session-format.md)).
- Trust information in this order: (1) the final saved session or user-confirmed JSON export; (2) metadata, provenance and connection contracts preserved with it; (3) current `rtc_catalog.json`, `catalog/openrtm_samples_catalog.json`, and the XML-derived `hakoniwa_catalog.json`; (4) the module's source documentation and RTC.xml or Hakoniwa XML; (5) reasoned inference. Label inference clearly and never present it as catalog or repository fact.
- Keep third-party RTC sources under `build/existing/` and generated RTC sources under `build/generated/`. Preserve source URLs for traceability.
- Do not claim an RTC or Hakoniwa asset exists unless `rtc_search.py`, `hakoniwa_search.py` or the catalog confirms it; preserve a Hakoniwa asset's profile scope and source hash. Do not claim compatibility unless the ports/interfaces support the proposed connection.
