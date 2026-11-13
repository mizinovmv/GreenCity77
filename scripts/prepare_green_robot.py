#!/usr/bin/env python3
"""Copy only the Green robot asset and prepare its URDF for a floating-base import."""
import argparse
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path


def prepare(source: Path, destination: Path) -> None:
    source = source.resolve()
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing asset: {destination}")
    original = source / "green_open.urdf"
    tree = ET.parse(original)
    robot = tree.getroot()
    meshes = {}
    for mesh in robot.iter("mesh"):
        filename = mesh.attrib["filename"]
        candidates = [source / filename, source / "meshes" / filename]
        matches = [path for path in candidates if path.is_file()]
        if not matches:
            raise FileNotFoundError(f"Missing mesh {filename} in {source}")
        path = matches[0]
        relative = path.relative_to(source).as_posix()
        mesh.set("filename", relative)
        meshes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    # The robot is free-floating. A synthetic world link in the source URDF must
    # not become a physical link or a fixed attachment to the factory floor.
    floating = robot.find("joint[@name='floating_base_joint']")
    world = robot.find("link[@name='world']")
    if floating is None or floating.attrib["type"] != "floating" or world is None:
        raise ValueError("Source floating-base structure differs from the inspected Green URDF")
    if floating.find("parent").attrib["link"] != "world":
        raise ValueError("Unexpected floating joint parent")
    other_world_joints = [
        joint for joint in robot.findall("joint")
        if joint is not floating
        and any(node.attrib.get("link") == "world" for node in list(joint))
    ]
    if other_world_joints:
        raise ValueError("World has other joint attachments; manual review required")
    robot.remove(floating)
    robot.remove(world)
    joints = [
        joint.attrib["name"] for joint in robot.findall("joint")
        if joint.attrib["type"] not in ("fixed", "floating")
    ]
    shutil.copytree(source, destination)
    output = destination / "green_arena.urdf"
    tree.write(output, encoding="utf-8", xml_declaration=True)
    manifest = {
        "source_directory": str(source),
        "source_urdf_sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
        "prepared_urdf_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "mesh_sha256": meshes,
        "actuated_joint_names": joints,
        "changes": ["resolve mesh paths within copied asset", "remove synthetic world and floating joint"],
        "preserved": ["joint axes and limits", "link mass and inertia", "collision and visual geometry"],
    }
    (destination / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"prepared_urdf": str(output), "num_joints": len(joints), "num_meshes": len(meshes)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.destination)
