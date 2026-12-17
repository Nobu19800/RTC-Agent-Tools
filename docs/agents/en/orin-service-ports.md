# ORiN2 providers and service ports

## Catalog and design

- Verify ORiN2 operations against the vendor's provider guide or the ORiN2 interface specification. Distinguish the controller from child objects. Record methods, properties, named `Execute` commands, parameter and return types, and their sources in `iso22166_202.xml`. Mark unknown access modes and types. Record when `CommandNames` cannot enumerate commands. Keep device-specific addresses, credentials, and measured values out of published catalog defaults.
- After editing XML, regenerate with `python scripts/build_orin_catalog.py` and check with `python scripts/build_orin_catalog.py --check`. Preserve `data.moduleKind: orin` and the provider catalog identity in Designer v2. Verify the node kind and ports in the saved session readback.
- Display one port for each actual RTC service port. When using the existing robot-arm common interfaces, preserve implemented port names such as `common` and `middle`, interface names, and consumer/provider polarity.
- Display the provider ports and operations defined in the catalog. Keep the full operation list visible when connections use only a subset. Map connections to the catalog's methods or named `Execute` commands. Use the provider's declared ports and include an operation mapping when multiple RTC operations share a provider port.

## Interoperability verification

- Follow the [runtime selection procedure](install-runtime.md#service-port-interop). Map each RTC operation to the provider object, method or command, argument conversion, and return conversion. Check the runtime service connection against the Designer proposal.
- Distinguish position, joint-angle, and image reads from motion, grasping, and setting writes. Start by checking per-operation return values and state readback against a mock backend. For hardware tests, limit reads to the user's authorized scope and obtain separate instructions for motion or configuration changes.
