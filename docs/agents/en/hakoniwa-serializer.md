# Hakoniwa DataPort interface and serializer

## C++ transport plugin

The Python and C++ byte transports are in `examples/hakoniwa_transport/`. Build the C++ plugin independently using the commands below. For the drone codecs and control RTC, configure `examples/hakoniwa_transport/cpp` in a separate build directory with `-DBUILD_TESTING=OFF`.

```bash
cmake -S examples/hakoniwa_transport -B build/hakoniwa-transport -DHAKONIWA_ROOT="$HAKONIWA_ROOT"
cmake --build build/hakoniwa-transport
```

On Ubuntu or WSL2, set `manager.modules.load_path` to the build output and preload `HakoniwaTransport.so` and the selected codecs with `manager.modules.preload`. The drone example uses `DronePduSerializers.so` for `hakoniwa:drone:{pose,takeoff,move,land}:legacy`. For each single-port connection set `dataport.interface_type=hakoniwa`, `dataport.marshaling_type`, `dataport.hakoniwa.robot`, `dataport.hakoniwa.channel`, and `dataport.hakoniwa.pdu_size`. Use push for RTC OutPorts and pull for RTC InPorts.

Verify successful PDU responses and pose changes for takeoff, movement, and landing. Register the WebSocket bridge before starting the simulation. Use `viewer-config-legacy.json` when the bridge publishes `Drone/pos` and `Drone/motor`. Use `viewer-config-fleets.json` for `DroneVisualStateArray`. Verify HTTP and WebSocket connectivity and decode a position frame that matches the viewer configuration.

Check the `viewerConfigPath` in the launcher's printed URL against the PDUs in the bridge configuration actually used at runtime. A WebSocket connection alone does not establish that the viewer is updating the pose. If a move succeeds and `Drone/pos` changes while the scene appears frozen, check the URL's `viewerConfigPath` and `wireVersion` against the transmitted PDU names and wire format first.

When the user requests automatic takeoff, wait for the simulator, RTC and PDU connections, and the first pose before requesting takeoff. Verify the acknowledgement. The standard TkJoyStick GUI can be used as supplied.

Use the custom interface and a type-specific serializer for each RTC–Hakoniwa DataPort edge. Preserve the typed RTC endpoint and map PDU type, robot, channel, capacity and binary layout. Keep module registration and connector creation out of RTC lifecycle callbacks. Verify actual binding and transfer before reporting the connection operational.

For an RTC/Hakoniwa edge use `dataport.interface_type: hakoniwa` and a type-specific `dataport.marshaling_type`. Record the RTC type and direction, PDU schema, robot, channel, capacity, format, field conversion, byte order, endpoint ownership, and verification status in the connection contract. Resolve mismatches and unimplemented bindings before runtime.

Keep typed ports and business logic in the RTC. Load transport modules via `manager.modules.load_path` and `manager.modules.preload` in rtc.conf. Supply robot, channel, capacity and codec settings through deployment/connection settings. Verify whether the rtshell version can create the single-ended binding. If it cannot, use a verified rtc.conf preconnection or external configuration-driven connector. Preserve normal CORBA behavior for RTC-to-RTC edges.

Treat PDU layouts independently. A 48-byte data payload and a 72-byte native format require an explicit mapping rather than interchangeable buffers. Confirm headers, offsets and padding against the selected native API, not just names or declared type. Keep serialization separate from endpoint access. First test codec round trips and failure cases, then verify factory registration, binding, runtime ownership, and actual native data transfer. Report each level separately.

See the [implementation and test example](../../../examples/hakoniwa_transport/README.md) and [verification requirements](verification.md).

## Commands and formats from the original guide

```text
RTCの型付きDataPort
  -> 型別シリアライザ（RTC/IDL型 <-> 箱庭PDUバイト列）
  -> 共通インターフェース（PDUバイト列のread/write）
  -> hakopy / 箱庭共有メモリ
```

```ini
manager.modules.load_path: /mnt/c/workspace/codex-test3/RTC-Agent-Tools/build/generated/common
manager.modules.preload: HakoniwaTransport.py, DroneSerializers.py
```

[Detailed original guide (Japanese)](../ja/hakoniwa-serializer.md)
