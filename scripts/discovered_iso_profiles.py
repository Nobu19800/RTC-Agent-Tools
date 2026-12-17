"""Validate and map catalogable OpenRTP SIM documents found on GitHub."""

import hashlib
import json
import re
import shlex
import uuid
import xml.etree.ElementTree as ET


ISO_PROFILE_FILENAME = "iso22166_202.xml"
ROS_PROFILE_FILENAME = "ROS.xml"
DISCOVERY_FILENAMES = (ISO_PROFILE_FILENAME, ROS_PROFILE_FILENAME)
ROS_NAMESPACE = "http://www.openrtp.org/namespaces/ros"
DISCOVERY_DIR = "profiles/iso22166-202/discovered"
MAX_PROFILE_BYTES = 256 * 1024
SIM_FIELDS = ("moduleName", "description", "manufacturer", "examples", "idnType",
              "properties", "ioVariables", "status", "services", "infra",
              "safeSecure", "modelling", "exeForm", "additionalInfo")
DIRECTIONS = {"IN": "input", "OUT": "output", "INOUT": "inout"}


def ordered_fields(node, fields, repeat=()):
    order = {tag: index for index, tag in enumerate(fields)}
    indices = [order.get(child.tag, -1) for child in node]
    if (-1 in indices or indices != sorted(indices) or node.attrib
            or any(len(node.findall(tag)) > 1 for tag in fields if tag not in repeat)):
        raise ValueError(f"Invalid OpenRTP SIM fields in {node.tag}")


def field(node, name, default=""):
    value = node.findtext(name)
    return default if value is None else value.strip()


def annotations(node):
    group = node.find("additionalInfo")
    if group is None:
        return {}
    ordered_fields(group, ("nv",), repeat=("nv",))
    result = {}
    for nv in group:
        ordered_fields(nv, ("name", "value"))
        name = field(nv, "name")
        if not name or nv.find("value") is None:
            raise ValueError("Invalid SIM name/value pair")
        # OpenRTP permits repeated names for some annotations.
        result.setdefault(name, field(nv, "value"))
    return result


def mapping(node):
    values = annotations(node)
    declared = json.loads(values.pop("rtc-agent-tools", "{}"))
    if not isinstance(declared, dict):
        raise ValueError("Invalid rtc-agent-tools annotation")
    return {**values, **declared}


def sim_document(raw):
    if len(raw) > MAX_PROFILE_BYTES:
        raise ValueError("SIM document exceeds size limit")
    xml = raw.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", xml, re.IGNORECASE):
        raise ValueError("DOCTYPE and entity declarations are unsupported")
    root = ET.fromstring(xml)
    if root.tag != "SIM":
        raise ValueError("Expected an unnamespaced OpenRTP SIM root")
    if any(node.attrib or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", node.tag)
           for node in root.iter()):
        raise ValueError("Expected unnamespaced OpenRTP elements without attributes")
    ordered_fields(root, SIM_FIELDS)
    if not field(root, "moduleName") or not field(root, "idnType/informationModelVersion"):
        raise ValueError("SIM moduleName and informationModelVersion are required")
    identity = root.find("idnType")
    ordered_fields(identity, ("moduleID", "informationModelVersion", "swAspects"), repeat=("swAspects",))
    for identifier in [*identity.findall("moduleID"), *identity.findall("swAspects")]:
        ordered_fields(identifier, ("mID", "iID"), repeat=("mID",))
        if any(not re.fullmatch(r"(?:[0-9a-fA-F]{2})+", child.text or "") for child in identifier):
            raise ValueError("Invalid SIM module ID")
    variables = root.find("ioVariables")
    if variables is not None:
        ordered_fields(variables, ("variable",), repeat=("variable",))
        for var in variables:
            ordered_fields(var, ("description", "name", "type", "unit", "ioType",
                                 "additionalInfo", "value", "moduleID"))
            if not field(var, "name") or field(var, "ioType") not in DIRECTIONS:
                raise ValueError("Invalid SIM variable name or direction")
    services = root.find("services")
    if services is not None:
        ordered_fields(services, ("NoOfBasicService", "NoOfOptionalService", "serviceProfile"),
                       repeat=("serviceProfile",))
        for item in services.findall("serviceProfile"):
            ordered_fields(item, ("id", "ifURL", "methodList", "pvType", "moType",
                                  "moduleID", "additionalInfo", "descriptionType"),
                           repeat=("methodList",))
            if not field(item, "id"):
                raise ValueError("Invalid SIM service ID")
            for method in item.findall("methodList"):
                ordered_fields(method, ("methodName", "argType", "retType", "moType",
                                        "reqProvType", "additionalInfo"), repeat=("argType",))
                if field(method, "reqProvType") not in ("REQUIRED", "PROVIDED"):
                    raise ValueError("Invalid SIM service direction")
    return root


def discovery_paths(directory):
    return sorted(path for name in DISCOVERY_FILENAMES for path in directory.glob(f"*/{name}"))


def ros_builder_record(raw, provenance):
    if len(raw) > MAX_PROFILE_BYTES:
        raise ValueError("ROS profile exceeds size limit")
    xml = raw.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", xml, re.IGNORECASE):
        raise ValueError("DOCTYPE and entity declarations are unsupported")
    root = ET.fromstring(xml)
    ns = "{" + ROS_NAMESPACE + "}"
    basic = root.findall(ns + "BasicInfo")
    if root.tag != ns + "ROSProfile" or len(basic) != 1:
        raise ValueError("Expected an OpenRTP ROSProfile with one BasicInfo")

    def attr(element, key):
        return element.get(ns + key, element.get(key, "")).strip()

    package, name = (attr(basic[0], key) for key in ("package_name", "node_name"))
    if not re.fullmatch(r"[a-z][a-z0-9_]*", package) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ValueError("Invalid ROSBuilder package or node name")
    description = attr(basic[0], "description")
    topics, services, parameters = [], [], []
    for item in root.findall(ns + "Topics"):
        role = {"Publish": "output", "Subscribe": "input"}.get(attr(item, "topic_role"))
        topic, type_name = (attr(item, key) for key in ("topic_name", "message_type"))
        if topic and type_name and role:
            topics.append(dict(name=topic, dataType=type_name, direction=role, transport="ROS 2 topic"))
    for tag, kind, roles in (
        ("Services", "service", {"Server": "server", "Client": "client"}),
        ("Actions", "action", {"ActionServer": "server", "ActionClient": "client"}),
    ):
        for item in root.findall(ns + tag):
            role = roles.get(attr(item, kind + "_role"))
            interface, type_name = (attr(item, kind + suffix) for suffix in ("_name", "_type"))
            if interface and type_name and role:
                services.append(dict(name=interface, dataType=type_name, kind=kind, role=role))
    for item in root.findall(ns + "Parameters"):
        parameter, type_name = (attr(item, key) for key in ("parameter_name", "data_type"))
        if parameter and type_name:
            parameters.append(dict(name=parameter, type=type_name))
    origin = provenance["repository"] + "/" + provenance["path"]
    return dict(moduleKind="ros2", catalogId=f"ros2:{package}/{name}", package=package,
                executable=name, moduleId=uuid.uuid5(uuid.NAMESPACE_URL, "github:" + origin).urn,
                description=description, interfaceSummary=description, category="Discovered ROSBuilder profiles",
                topics=topics, servicesAndActions=services, parameters=parameters, launch=None,
                distributionNote="ROSBuilder node name; executable and launch are unverified.",
                profile=dict(format="OpenRTP ROSBuilder", namespace=ROS_NAMESPACE),
                source=dict(github=provenance, urls=[provenance["url"]]))


def discovered_record(raw, provenance):
    if provenance["path"].rsplit("/", 1)[-1] == ROS_PROFILE_FILENAME:
        return ros_builder_record(raw, provenance)
    return module_record(raw, provenance)


def module_record(raw, provenance):
    root = sim_document(raw)
    declared = mapping(root)
    kind = declared.get("moduleKind")
    name = field(root, "moduleName")
    description = field(root, "description")
    package = declared.get("package", declared.get("rosPackage", ""))
    if kind is None:
        for form in root.findall("exeForm/exeForm"):
            command = shlex.split(field(form, "shellCmd"))
            if len(command) >= 4 and command[:2] == ["ros2", "run"] and command[3] == name:
                kind, package = "ros2", command[2]
                break
    if kind not in ("ros2", "hakoniwa"):
        raise ValueError("SIM does not explicitly identify a ROS 2 node or Hakoniwa asset")

    origin = provenance["repository"] + "/" + provenance["path"]
    profile = dict(format="OpenRTP SIM", namespace="", targetStandard="ISO 22166-202:2025",
                   conformanceStatus="not-assessed",
                   informationModelVersion=field(root, "idnType/informationModelVersion"))
    source = {"github": provenance, "urls": [provenance["url"]]}
    record = dict(moduleKind=kind, description=description, profile=profile, source=source,
                  moduleId=uuid.uuid5(uuid.NAMESPACE_URL, "github:" + origin).urn)
    variables = []
    for var in root.findall("ioVariables/variable"):
        type_name = field(var, "type")
        if type_name:
            variables.append((field(var, "name"), type_name, DIRECTIONS[field(var, "ioType")], mapping(var)))
    services = []
    for service in root.findall("services/serviceProfile"):
        info = mapping(service)
        interface_kind = info.get("kind", "service")
        for method in service.findall("methodList"):
            type_name = field(method, "retType")
            if interface_kind in ("service", "action") and re.fullmatch(
                    r"[a-z][a-z0-9_]*/" + ("srv" if interface_kind == "service" else "action")
                    + r"/[A-Za-z][A-Za-z0-9_]*", type_name):
                services.append(dict(name=field(service, "id"), dataType=type_name,
                                     kind=interface_kind,
                                     role="client" if field(method, "reqProvType") == "REQUIRED" else "server"))
    if kind == "ros2":
        if (not isinstance(package, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", package)
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", name)):
            raise ValueError("Invalid ROS 2 package or executable name")
        topics = [dict(name=n, dataType=t, direction=d, transport="ROS 2 topic")
                  for n, t, d, _ in variables if d != "inout" and
                  re.fullmatch(r"[a-z][a-z0-9_]*/msg/[A-Za-z][A-Za-z0-9_]*", t)]
        parameters = []
        for prop in root.findall("properties/property"):
            param = {"name": field(prop, "name"), "type": field(prop, "type")}
            if param["name"] and param["type"]:
                if prop.find("value") is not None:
                    value = field(prop, "value")
                    try:
                        parsed = json.loads(value)
                        json.dumps(parsed, allow_nan=False)
                        param["default"] = parsed
                    except ValueError:
                        param["default"] = value
                parameters.append(param)
        return dict(record, catalogId=f"ros2:{package}/{name}", package=package, executable=name,
                    category="Discovered SIM profiles", interfaceSummary=description,
                    topics=topics, servicesAndActions=services, parameters=parameters,
                    distributionNote="Third-party SIM profile; distribution and launch are unverified.", launch=None)

    ports, io_variables = [], []
    for index, (port_name, type_name, direction, info) in enumerate(variables, 1):
        variable = dict(id=f"pdu-{index}", name=port_name, dataType=type_name, direction=direction)
        for key, expected in (("robot", str), ("transport", str), ("pduName", str),
                              ("channelId", int), ("capacityBytes", int)):
            value = info.get(key)
            if type(value) is expected and (expected is str or value >= 0):
                if key == "capacityBytes" and value == 0:
                    continue
                variable[key] = value
        io_variables.append(variable)
        for direction_name in (("in", "out") if direction == "inout" else
                               ("in",) if direction == "input" else ("out",)):
            ports.append(dict(variable, id=f"pdu-{index}-{direction_name}", portType="data",
                              direction=direction_name, sourceVariableId=variable["id"]))
    asset_id = hashlib.sha256(origin.encode()).hexdigest()[:24]
    source["repository"] = provenance["repository"]
    return dict(record, id=asset_id, catalogId=f"hakoniwa.discovered.{asset_id}", componentName=name,
                manufacturer=field(root, "manufacturer"), ports=ports, services=services,
                catalogReferences=[], properties={}, ioVariables=io_variables, requirements=[], constraints=[],
                evidence={"sources": [{"description": provenance["url"]}]},
                executable={"command": "", "arguments": [], "workingDirectory": "",
                            "environment": {}, "pathReferences": {}, "dependencies": []})


def discovered_records(root, kind):
    for path in discovery_paths(root / DISCOVERY_DIR):
        raw = path.read_bytes()
        provenance = json.loads(path.with_name("source.json").read_bytes())
        record = discovered_record(raw, provenance)
        if record["moduleKind"] != kind:
            continue
        path_key, hash_key = ("profilePath", "profileSha256") if kind == "ros2" else ("path", "sha256")
        record["source"].update({path_key: path.relative_to(root).as_posix(),
                                 hash_key: hashlib.sha256(raw).hexdigest()})
        yield record
