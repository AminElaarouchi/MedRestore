"""Check deliverable coverage against the MedRestore contract baseline."""

from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "docs/sprints"
BPMN_NAMESPACE_PATHS = {
    "/spec/BPMN/20100524/MODEL": "b",
    "/spec/BPMN/20100524/DI": "d",
    "/spec/DD/20100524/DI": "di",
}
OWNERS = {
    "image-service": "Image",
    "restoration-service": "Restauration",
    "comparison-service": "Comparaison",
    "ai-inference": "IA",
}


def verify_rest(conception):
    documented = set(re.findall(r"^\| (\w+) \| (GET|POST) (\S+) \|", conception, re.M))
    expected = set()
    public_paths = set()
    for visibility in ("public", "internal"):
        spec = json.loads((ROOT / f"contracts/openapi/{visibility}.openapi.json").read_text("utf-8"))
        for path, operations in spec["paths"].items():
            for method, operation in operations.items():
                if method in {"get", "post"}:
                    expected.add((OWNERS[operation["x-service"]], method.upper(), path))
                    if visibility == "public":
                        public_paths.add(path)
    assert documented == expected, (expected - documented, documented - expected)

    config = ROOT / "backend/api-gateway/src/main/resources/application.yml"
    paths = re.findall(r"^\s+- Path=(.+)$", config.read_text("utf-8"), re.M)
    assert {path for line in paths for path in line.split(",")} == public_paths
    print(f"REST: {len(expected)} documented operations, {len(public_paths)} gateway paths")


def verify_bpmn(path):
    # OMG namespace URIs are XML identifiers. ElementTree never fetches them.
    parser = ET.iterparse(path, events=("start-ns",))
    namespaces = {}
    for _, (_, uri) in parser:
        parts = urlsplit(uri)
        if (parts.scheme, parts.netloc, parts.query, parts.fragment) == ("http", "www.omg.org", "", ""):
            if alias := BPMN_NAMESPACE_PATHS.get(parts.path):
                namespaces[alias] = uri
    assert set(namespaces) == set(BPMN_NAMESPACE_PATHS.values()), (path, "Missing BPMN namespaces")
    root = parser.root
    assert root.tag == f"{{{namespaces['b']}}}definitions", path
    process = root.find("b:process", namespaces)
    assert process is not None, (path, "Missing BPMN process")
    nodes = {
        element.get("id"): element
        for element in process
        if element.tag.rsplit("}", 1)[-1].endswith(("Event", "Task", "Gateway"))
    }
    flows = process.findall("b:sequenceFlow", namespaces)
    flow_ids = [flow.get("id") for flow in flows]
    lane_nodes = [ref.text for ref in process.findall(".//b:flowNodeRef", namespaces)]
    assert Counter(lane_nodes) == Counter(nodes.keys()), path
    assert len(set(flow_ids)) == len(flow_ids), path
    for node_id, node in nodes.items():
        incoming = {ref.text for ref in node.findall("b:incoming", namespaces)}
        outgoing = {ref.text for ref in node.findall("b:outgoing", namespaces)}
        assert incoming == {f.get("id") for f in flows if f.get("targetRef") == node_id}, path
        assert outgoing == {f.get("id") for f in flows if f.get("sourceRef") == node_id}, path
    shapes = {item.get("bpmnElement") for item in root.findall(".//d:BPMNShape", namespaces)}
    assert set(nodes).issubset(shapes), path
    edges = root.findall(".//d:BPMNEdge", namespaces)
    assert Counter(edge.get("bpmnElement") for edge in edges) == Counter(flow_ids), path
    assert all(len(edge.findall("di:waypoint", namespaces)) >= 2 for edge in edges), path
    reached = {node_id for node_id, node in nodes.items() if node.tag.endswith("startEvent")}
    while True:
        targets = reached | {f.get("targetRef") for f in flows if f.get("sourceRef") in reached}
        if targets == reached:
            break
        reached = targets
    assert reached == set(nodes), path


def verify_diagram_deliverables():
    kinds = ("use-cases", "classes", "sequence", "components")
    services = ("gateway", "image", "restoration", "comparison", "inference")
    expected = {"global-use-cases"} | {f"{service}-{kind}" for service in services for kind in kinds}
    assert {path.stem for path in (DESIGN / "uml").glob("*.puml")} == expected
    diagrams = list((DESIGN / "bpmn").glob("*.bpmn"))
    assert {path.stem for path in diagrams} == {"import", "restoration", "comparison"}
    for path in diagrams:
        verify_bpmn(path)
    print(f"Diagrams: {len(expected)} UML sources, {len(diagrams)} BPMN models with diagram interchange")


def verify_events(conception, architecture):
    schema = json.loads((DESIGN / "events/schemas.json").read_text("utf-8"))
    mappings = {"restoration": "restorationId", "comparison": "observationId"}
    assert schema["oneOf"] == [{"$ref": f"#/$defs/{name}Requested"} for name in mappings]
    for key, resource in mappings.items():
        fields = schema["$defs"][f"{key}Requested"]["properties"]
        topic = fields["type"]["const"]
        assert topic == f"{key}.requested.v1"
        assert resource in fields["payload"]["required"]
        assert topic in conception and topic in architecture
    print(f"Events: {len(mappings)} versioned routing keys with documented payloads")


if __name__ == "__main__":
    architecture = (DESIGN / "sprint-1-architecture.md").read_text("utf-8")
    conception = (DESIGN / "sprint-2-conception.md").read_text("utf-8")
    verify_rest(conception)
    verify_diagram_deliverables()
    verify_events(conception, architecture)
