"""Probe only the selected NameService binding, without dereferencing RTC IORs."""
import sys

import CosNaming
from omniORB import CORBA
import RTC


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
        if not entries:
            _, iterator = root.list(1)
            if iterator is not None:
                iterator.destroy()
            return 0
        mode, *values = entries if entries[0].startswith("--") else ["--lookup", *entries]
        context, instance, *checks = values

        def resolve(instance_name):
            names = [CosNaming.NameComponent(*entry.rsplit(".", 1))
                     for entry in (context, instance_name)]
            return root.resolve(names)

        try:
            reference = resolve(instance)
        except CosNaming.NamingContext.NotFound:
            return 1
        if mode == "--lookup":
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
        if mode == "--connected":
            source_port, target_instance, target_port, data_type = checks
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
            for port, role in ((source, "DataOutPort"), (target, "DataInPort")):
                props = {prop.name: prop.value.value() for prop in port.get_port_profile().properties}
                if props.get("port.port_type") != role or props.get("dataport.data_type") not in (
                    data_type, f"IDL:{data_type.replace('::', '/')}:1.0",
                ):
                    print(f"Live port differs from design: {port.get_port_profile().name}", file=sys.stderr)
                    return 2
            return 0 if any(
                len(conn.ports) == 2 and any(port._is_equivalent(target) for port in conn.ports)
                for conn in source.get_connector_profiles()
            ) else 1
        return 2
    except CORBA.SystemException as error:
        print(error, file=sys.stderr)
        return 2
    finally:
        orb.destroy()


if __name__ == "__main__":
    raise SystemExit(main())
