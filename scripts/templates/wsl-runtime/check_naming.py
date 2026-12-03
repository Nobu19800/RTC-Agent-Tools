"""Inspect or operate on RTCs in the generated system's NameService context."""
import json
import os
from pathlib import Path
import struct
import sys
import time

import CosNaming
from omniORB import CORBA
from omniORB import any as corba_any
import RTC
import SDOPackage


def ior_endpoints(ior):
    """Read host and port from the IOR's standard TAG_INTERNET_IOP profiles."""
    def reader(data, offset):
        endian = "<" if data[0] == 1 else ">"

        def number(fmt):
            nonlocal offset
            size = struct.calcsize(fmt)
            offset += -offset % size
            value = struct.unpack_from(endian + fmt, data, offset)[0]
            offset += size
            return value

        def sequence():
            nonlocal offset
            length = number("I")
            value = data[offset:offset + length]
            offset += length
            return value

        return number, sequence

    number, sequence = reader(bytes.fromhex(ior.removeprefix("IOR:")), 1)
    sequence()  # Repository ID.
    for _ in range(number("I")):
        tag = number("I")
        profile = sequence()
        if tag == 0:
            field, string = reader(profile, 3)  # Byte order plus IIOP major and minor.
            host = string().rstrip(b"\0").decode("ascii")
            yield host, field("H")


def main():
    address, *entries = sys.argv[1:]
    orb = CORBA.ORB_init([
        sys.argv[0], "-ORBclientCallTimeOutPeriod", "5000",
        "-ORBclientConnectTimeOutPeriod", "2000",
    ], CORBA.ORB_ID)
    try:
        reference = orb.string_to_object(f"corbaloc::{address}/NameService")
        root = reference._narrow(CosNaming.NamingContext)
        if root is None:
            return 2
        if not entries or entries == ["--probe-root"]:
            _, iterator = root.list(1)
            if iterator is not None:
                iterator.destroy()
            if entries:
                print(orb.object_to_string(root))
            else:
                print("NameService reachable.")
            return 0
        mode, *values = entries if entries[0].startswith("--") else ["--lookup", *entries]
        if mode in ("--status", "--set-config"):
            return manage_rtcs(root, mode, values)
        context, instance, *checks = values

        def path(instance_name):
            return [CosNaming.NameComponent(*entry.rsplit(".", 1))
                    for entry in (context, instance_name)]

        def resolve(instance_name):
            return root.resolve(path(instance_name))

        if mode == "--binding-ior":
            try:
                ior = orb.object_to_string(resolve(instance))
                print(ior)
                if checks == ["--ports"]:
                    for port in sorted({port for _, port in ior_endpoints(ior)}):
                        print(port)
            except CosNaming.NamingContext.NotFound:
                return 1
            return 0
        if mode in ("--record-ior", "--same-ior", "--unbind-ior"):
            file = Path(checks[0])
            started = time.monotonic()
            try:
                ior = orb.object_to_string(resolve(instance))
            except CosNaming.NamingContext.NotFound:
                if mode == "--unbind-ior":
                    log_timing(checks[1:], instance, "registration_cleanup", started)
                return 1 if mode == "--record-ior" else 0
            if mode == "--record-ior":
                expected_host, expected_port = checks[1:]
                if (expected_host, int(expected_port)) not in ior_endpoints(ior):
                    print("RTC registration does not advertise the owned endpoint", file=sys.stderr)
                    return 2
                file.write_text(ior + "\n", encoding="ascii")
                return 0
            if not file.is_file() or file.read_text(encoding="ascii").strip() != ior:
                print("RTC registration IOR differs from the recorded reference", file=sys.stderr)
                return 2
            if mode == "--unbind-ior":
                root.unbind(path(instance))
                log_timing(checks[1:], instance, "registration_cleanup", started)
                print(f"Removed matching stale registration: {instance}")
            return 0

        if mode == "--wait-absent":
            started = time.monotonic()
            for _ in range(20):
                try:
                    resolve(instance)
                except CosNaming.NamingContext.NotFound:
                    log_timing(checks, instance, "registration_wait", started)
                    return 0
                time.sleep(0.5)
            log_timing(checks, instance, "registration_timeout", started)
            return 2
        try:
            reference = resolve(instance)
        except CosNaming.NamingContext.NotFound:
            return 1
        if mode == "--lookup":
            return 0
        if mode == "--owned-ior-endpoint":
            address, port = checks
            endpoints = set(ior_endpoints(orb.object_to_string(reference)))
            expected_port = int(port)
            candidates = {number for host, number in endpoints if host == address
                          and (expected_port == 0 or number == expected_port)}
            if len(candidates) != 1 or 0 in candidates or any(number == 0 for _, number in endpoints):
                print("Registered IOR has no unambiguous matching RTC endpoint", file=sys.stderr)
                return 2
            print(candidates.pop())
            return 0
        rtc = reference._narrow(RTC.RTObject)
        if rtc is None:
            return 2
        if mode == "--owned":
            name, expected_address = checks
            profile = rtc.get_component_profile()
            values = {item.name: item.value.value() for item in profile.properties}
            if (profile.type_name == name and profile.instance_name + ".rtc" == instance
                    and values.get("naming.formats") == context + "/%n.rtc"):
                for endpoint in values.get("corba.endpoints_ipv4", "").split(","):
                    address, _, port = endpoint.strip().rpartition(":")
                    if address == expected_address and port.isascii() and port.isdigit():
                        print(port)
                        return 0
            return 2
        if mode in ("--connected", "--connect", "--disconnect", "--connected-standard", "--connect-standard"):
            strict = mode.endswith("-standard")
            source_port, target_instance, target_port, source_type, target_type, *settings = checks
            properties = dict(line.split("\t", 1) for line in Path(settings[0]).read_text(
                encoding="utf-8").splitlines()) if settings else {}
            if properties:
                properties = {"dataport.interface_type": "corba_cdr", "dataport.dataflow_type": "push",
                              "dataport.subscription_type": "flush", **properties}
            try:
                peer = resolve(target_instance)._narrow(RTC.RTObject)
            except CosNaming.NamingContext.NotFound:
                return 2

            def find_port(component, name):
                return next((port for port in component.get_ports()
                             if port.get_port_profile().name.partition(".")[2] == name), None)

            source, target = find_port(rtc, source_port), find_port(peer, target_port)
            if source is None or target is None:
                return 2
            serializer = properties.get("dataport.marshaling_type", "cdr")
            for port, role, data_type in ((source, "DataOutPort", source_type), (target, "DataInPort", target_type)):
                props = {prop.name: prop.value.value() for prop in port.get_port_profile().properties}
                if props.get("port.port_type") != role or props.get("dataport.data_type") not in (
                    data_type, f"IDL:{data_type.replace('::', '/')}:1.0",
                ):
                    print(f"Live port differs from design: {port.get_port_profile().name}", file=sys.stderr)
                    return 2
                if strict:
                    for key in ("dataport.interface_type", "dataport.dataflow_type", "dataport.subscription_type"):
                        offered = {value.strip().lower() for value in str(props.get(key, "")).split(",")}
                        wildcard = key == "dataport.subscription_type" and "any" in offered
                        if properties.get(key) not in offered and not wildcard:
                            print(f"{role} does not advertise {key}={properties.get(key)}", file=sys.stderr)
                            return 2
                advertised = str(props.get("dataport.marshaling_types", "")).replace(" ", "").split(",")
                if serializer != "cdr" and serializer not in advertised:
                    print(f"{role} does not advertise serializer {serializer}", file=sys.stderr)
                    return 2
            for conn in source.get_connector_profiles():
                if len(conn.ports) != 2 or not any(port._is_equivalent(target) for port in conn.ports):
                    continue
                actual = {prop.name: str(prop.value.value()) for prop in conn.properties}
                if all(actual.get(key) == value for key, value in properties.items()):
                    if mode == "--disconnect":
                        result = source.disconnect(conn.connector_id)
                        if result != RTC.RTC_OK or any(
                            remaining.connector_id == conn.connector_id for remaining in source.get_connector_profiles()
                        ):
                            print(f"Could not disconnect {conn.connector_id}: {result}", file=sys.stderr)
                            return 2
                    return 0
                print("Existing connector has different properties", file=sys.stderr)
                return 2
            if mode == "--disconnect":
                return 0
            if mode in ("--connected", "--connected-standard"):
                return 1
            profile = RTC.ConnectorProfile(
                Path(settings[0]).stem.removesuffix(".connector"), "", [source, target],
                [SDOPackage.NameValue(key, corba_any.to_any(value)) for key, value in properties.items()],
            )
            result, _ = source.connect(profile)
            if result != RTC.RTC_OK:
                print(f"PortService.connect returned {result}", file=sys.stderr)
                return 2
            return 0
        return 2
    except CORBA.SystemException as error:
        print(error, file=sys.stderr)
        return 2
    finally:
        orb.destroy()


def manage_rtcs(root, mode, values):
    design = json.loads(Path(os.environ["RTC_FINAL_SESSION"]).read_bytes())
    context = os.environ["RTC_CONTEXT"].rsplit(".", 1)
    components = {node["id"]: node["data"]["instanceName"] for node in design["components"]}
    if mode == "--set-config" and (len(values) != 3 or values[0] not in components):
        print("Usage: set_config.bat <component ID> <parameter name> <value>", file=sys.stderr)
        print("Component IDs: " + ", ".join(components), file=sys.stderr)
        return 2
    identifiers = components if mode == "--status" else [values[0]]
    failed = False
    for identifier in identifiers:
        instance = components[identifier]
        path = [CosNaming.NameComponent(*context), CosNaming.NameComponent(instance, "rtc")]
        try:
            rtc = root.resolve(path)._narrow(RTC.RTObject)
            if rtc is None:
                raise ValueError("binding is not an RTC")
            if mode == "--set-config":
                set_active_config(rtc, values[1], values[2])
                print(f"{identifier} ({instance}): updated {values[1]}")
            else:
                states = [str(ec.get_component_state(rtc)).removesuffix("_STATE")
                          for ec in rtc.get_owned_contexts() + rtc.get_participating_contexts()]
                connections = {profile.connector_id for port in rtc.get_ports()
                               for profile in port.get_connector_profiles()}
                print(f"{identifier} ({instance}): {', '.join(states) or 'No execution context'}, "
                      f"connections: {len(connections)}")
        except CosNaming.NamingContext.NotFound:
            print(f"{identifier} ({instance}): not registered, connections: 0")
            failed |= mode == "--set-config"
        except (CORBA.SystemException, ValueError, SDOPackage.InvalidParameter,
                SDOPackage.NotAvailable, SDOPackage.InternalError) as error:
            print(f"{identifier} ({instance}): {error}", file=sys.stderr)
            failed = True
    return 2 if failed else 0


def set_active_config(rtc, name, value):
    config = rtc.get_configuration()
    active = config.get_active_configuration_set()
    if not any(item.name == name for item in active.configuration_data):
        raise ValueError(f"{name} is not in the active configuration set {active.id}")
    update = SDOPackage.ConfigurationSet(active.id, active.description,
                                        [SDOPackage.NameValue(name, corba_any.to_any(value))])
    if not config.set_configuration_set_values(update) or not config.activate_configuration_set(active.id):
        raise ValueError(f"Could not update or activate configuration set {active.id}")
    actual = {item.name: str(item.value.value()) for item in config.get_active_configuration_set().configuration_data}
    if actual.get(name) != value:
        raise ValueError("Configuration readback differs from the requested value")


def log_timing(options, instance, phase, started):
    if options:
        path = Path(options[0])
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            label = options[1] if len(options) > 1 else instance
            print(f"{label}\t{phase}\t{time.monotonic()-started:.3f}s", file=stream)


if __name__ == "__main__":
    raise SystemExit(main())
