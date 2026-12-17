"""Read and write the OpenRTP JAXB SIM format used by catalog profiles."""

import json
import shlex
import uuid
import xml.etree.ElementTree as ET

DIRECTIONS = {"input": "IN", "output": "OUT", "inout": "INOUT"}


def element(parent, name, value=None):
    child = ET.SubElement(parent, name)
    if value is not None:
        child.text = str(value)
    return child


def write_metadata(parent, data):
    if data:
        nv = element(element(parent, "additionalInfo"), "nv")
        element(nv, "name", "rtc-agent-tools")
        element(nv, "value", json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def metadata(parent):
    for nv in parent.findall("additionalInfo/nv"):
        if nv.findtext("name") == "rtc-agent-tools":
            return json.loads(nv.findtext("value"))
    return {}


def render_profile(record):
    data = dict(record)
    data.pop("profile", None)
    source = data.pop("source")
    provenance = {key: value for key, value in source.items()
                  if key not in {"path", "sha256", "profilePath", "profileSha256"}}
    ros = data["moduleKind"] == "ros2"
    data.pop("ports", None)  # Catalog ports, when applicable, are derived from SIM variables.
    root = ET.Element("SIM")
    element(root, "moduleName", data.pop("executable" if ros else "componentName"))
    element(root, "description", data.pop("description"))
    element(root, "manufacturer", data.pop("manufacturer", ""))
    if not ros:
        element(root, "examples", data.pop("examples"))
    identity = element(root, "idnType")
    identifier = uuid.UUID(data.pop("moduleId"))
    module_id = element(identity, "moduleID")
    # Preserve the local UUID in the JAXB list of 31 hex octets.
    for byte in identifier.bytes + bytes(15):
        element(module_id, "mID", f"{byte:02X}")
    element(module_id, "iID", "00")
    element(identity, "informationModelVersion", "1.0.0")

    properties = element(root, "properties")
    for parameter in data.pop("parameters", []):
        prop = element(properties, "property")
        element(prop, "name", parameter["name"])
        element(prop, "type", parameter["type"])
        element(prop, "immutable", "false")
        if "default" in parameter:
            element(prop, "value", json.dumps(parameter["default"], ensure_ascii=False))
    variables = element(root, "ioVariables")
    for record in data.pop("topics" if ros else "ioVariables"):
        fields = dict(record)
        variable = element(variables, "variable")
        if "description" in fields:
            element(variable, "description", fields.pop("description"))
        element(variable, "name", fields.pop("name" if ros else "id"))
        if "dataType" in fields:
            element(variable, "type", fields.pop("dataType"))
        direction = fields.pop("direction")
        element(variable, "ioType", DIRECTIONS[direction])
        write_metadata(variable, fields)
    element(root, "status")
    services = element(root, "services")
    interfaces = data.pop("servicesAndActions" if ros else "services")
    element(services, "NoOfBasicService", len(interfaces))
    element(services, "NoOfOptionalService", 0)
    for record in interfaces:
        fields = dict(record)
        profile = element(services, "serviceProfile")
        name = fields.pop("name")
        element(profile, "id", name)
        if ros:
            method = element(profile, "methodList")
            element(method, "methodName", name)
            element(method, "retType", fields.pop("dataType", ""))
            element(method, "reqProvType", "REQUIRED" if fields.get("role") == "client" else "PROVIDED")
        write_metadata(profile, fields)
    element(root, "infra")
    launch = data.pop("launch" if ros else "executable")
    if launch is not None:
        launch = dict(launch)
        form = element(element(root, "exeForm"), "exeForm")
        # The XML describes a command; catalog consumers still use an argv list.
        command = launch.pop("command")
        arguments = launch.pop("arguments")
        element(form, "exeFileURL", command)
        element(form, "shellCmd", shlex.join([command, *arguments]))
        write_metadata(form, dict(launch, arguments=arguments))
    write_metadata(root, dict(data, source=provenance))
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def hakoniwa_ports(variables):
    ports = []
    seen = set()
    for variable in variables:
        var_id = variable["id"]
        if var_id in seen:
            raise ValueError(f"Duplicate variable: {var_id}")
        seen.add(var_id)
        if variable.get("channelId", 0) < 0 or variable.get("capacityBytes", 1) <= 0:
            raise ValueError(f"Invalid PDU channel or capacity: {var_id}")
        directions = {"input": ("in",), "output": ("out",), "inout": ("in", "out")}
        for direction in directions[variable["direction"]]:
            port = {key: value for key, value in variable.items() if key not in ("id", "direction")}
            port_id = var_id + "-" + direction if variable["direction"] == "inout" else var_id
            ports.append(dict(port, id=port_id, name=port_id, portType="data", direction=direction,
                              sourceVariableId=var_id, sourceDirection=variable["direction"]))
    return ports


def read_profile(raw):
    root = ET.fromstring(raw)
    if root.tag != "SIM":
        raise ValueError("Expected an OpenRTP SIM profile")
    data = metadata(root)
    ros = data["moduleKind"] == "ros2"
    data["description"] = root.findtext("description", "")
    data["executable" if ros else "componentName"] = root.findtext("moduleName")
    identity = root.find("idnType")
    octets = bytes.fromhex("".join(item.text for item in identity.findall("moduleID/mID")))
    if len(octets) != 31:
        raise ValueError("Expected 31 module ID octets")
    data["moduleId"] = uuid.UUID(bytes=octets[:16]).urn
    data["profile"] = {
        "targetStandard": "ISO 22166-202:2025",
        "format": "OpenRTP SIM",
        "namespace": "",
        "informationModelVersion": identity.findtext("informationModelVersion"),
        "conformanceStatus": "not-assessed",
    }
    if not ros:
        data["manufacturer"] = root.findtext("manufacturer", "")
        data["examples"] = root.findtext("examples", "")
    else:
        data["parameters"] = []
        for prop in root.findall("properties/property"):
            parameter = {"name": prop.findtext("name"), "type": prop.findtext("type")}
            if prop.find("value") is not None:
                parameter["default"] = json.loads(prop.findtext("value"))
            data["parameters"].append(parameter)
    variables = []
    for var in root.findall("ioVariables/variable"):
        fields = metadata(var)
        fields["name" if ros else "id"] = var.findtext("name")
        fields["direction"] = next(key for key, value in DIRECTIONS.items()
                                   if value == var.findtext("ioType"))
        if var.find("type") is not None:
            fields["dataType"] = var.findtext("type")
        if var.find("description") is not None:
            fields["description"] = var.findtext("description")
        variables.append(fields)
    data["topics" if ros else "ioVariables"] = variables
    if data["moduleKind"] == "hakoniwa":
        data["ports"] = hakoniwa_ports(variables)
    services = []
    for service in root.findall("services/serviceProfile"):
        fields = dict(metadata(service), name=service.findtext("id"))
        if data_type := service.findtext("methodList/retType"):
            fields["dataType"] = data_type
        services.append(fields)
    data["servicesAndActions" if ros else "services"] = services
    form = root.find("exeForm/exeForm")
    data["launch" if ros else "executable"] = (
        None if form is None else dict(metadata(form), command=form.findtext("exeFileURL"))
    )
    return data
