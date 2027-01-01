# -*- coding: utf-8 -*-
"""Promo stills and turntable/gate animation from the checked CatFeeder-T assembly STLs.

Does not change model geometry. Outputs are model renders, not photographs of a physical unit.
"""
from __future__ import annotations

import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "freecad"))
STL_DIR = os.path.join(ROOT, "asm_stl")
MANIFEST = os.path.join(ROOT, "manifest.json")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

MM = 0.001  # assembly STLs are in millimetres
GATE_PIVOT_MM = Vector((
    181.5 * math.cos(math.radians(112.0)),
    181.5 * math.sin(math.radians(112.0)),
    0.0,
))
GATE_OPEN_DEG = 42.0

# PETG-like colours. Gate is distinctly red against the gray shell.
MATTE = {
    "base": (0.14, 0.15, 0.16, 1.0),
    "float_plate": (0.42, 0.28, 0.27, 1.0),
    "pinion_n20": (0.55, 0.48, 0.22, 1.0),
    "turntable": (0.28, 0.42, 0.32, 1.0),
    "liner_tray": (0.78, 0.79, 0.76, 1.0),
    "plate_top": (0.62, 0.52, 0.32, 1.0),
    "plate_bottom": (0.62, 0.52, 0.32, 1.0),
    "chute_v2": (0.40, 0.52, 0.62, 1.0),
    "service_deck": (0.46, 0.48, 0.52, 1.0),
    "hopper_v2": (0.70, 0.72, 0.76, 1.0),
    "hopper_lid_v2": (0.40, 0.42, 0.45, 1.0),
    "dome_lower": (0.34, 0.36, 0.39, 1.0),
    "dome_upper": (0.38, 0.40, 0.43, 1.0),
    "gate_shutter": (0.48, 0.05, 0.045, 1.0),
    "gate_bracket": (0.32, 0.33, 0.36, 1.0),
    "pcb_mount_v2": (0.30, 0.32, 0.36, 1.0),
    "rotor": (0.70, 0.46, 0.18, 1.0),
}

EXPLODE_Z_MM = {
    "hopper_lid_v2": 260, "hopper_v2": 165, "dome_upper": 115,
    "service_deck": 62, "plate_top": 42, "rotor": 30, "plate_bottom": 18,
    "chute_v2": 45, "dome_lower": 0, "gate_shutter": 65, "gate_bracket": 0,
    "liner_tray": 68, "turntable": 42, "pinion_n20": 14, "float_plate": 0,
    "pcb_mount_v2": 0, "base": 0,
}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.fps = 24
    if hasattr(scene, "eevee"):
        eevee = scene.eevee
        if hasattr(eevee, "taa_render_samples"):
            eevee.taa_render_samples = 8
        if hasattr(eevee, "use_shadows"):
            eevee.use_shadows = True
        if hasattr(eevee, "use_gtao"):
            eevee.use_gtao = True
        if hasattr(eevee, "gtao_distance"):
            eevee.gtao_distance = 0.25
        if hasattr(eevee, "shadow_ray_count"):
            eevee.shadow_ray_count = 2
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.8
    world = bpy.data.worlds.new("PromoWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.78, 0.79, 0.81, 1.0)
    bg.inputs[1].default_value = 1.0
    return scene


def make_material(name, rgba, roughness=0.62):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.18
    return mat


def import_stl(path, name):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    created = [o for o in bpy.data.objects if o not in before]
    if not created:
        raise RuntimeError(f"STL import created no object: {path}")
    obj = created[0]
    obj.name = name
    obj.scale = (MM, MM, MM)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.select_set(False)
    return obj


def add_ground():
    bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, -0.0004))
    ground = bpy.context.active_object
    ground.name = "ground"
    mat = make_material("ground_mat", (0.78, 0.79, 0.81, 1.0), roughness=0.85)
    ground.data.materials.append(mat)

    # Studio cyclorama so the ground/world horizon does not cut across the frame.
    bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, -8.0, 8.0))
    back = bpy.context.active_object
    back.name = "backdrop"
    back.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0))
    back.data.materials.append(mat)
    return ground


def add_lights():
    def area(name, loc, rot, size, energy, color=(1, 1, 1)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lit = bpy.context.active_object
        lit.name = name
        lit.rotation_euler = Euler(rot)
        lit.data.size = size
        lit.data.energy = energy
        lit.data.color = color
        if hasattr(lit.data, "spread"):
            lit.data.spread = math.radians(160)
        return lit

    area("key", (0.55, 0.70, 0.85), (math.radians(-50), 0.0, math.radians(35)), 0.7, 45)
    area("fill", (-0.70, 0.35, 0.55), (math.radians(-40), 0.0, math.radians(-50)), 0.9, 16, (0.92, 0.95, 1.0))
    area("rim", (-0.15, -0.80, 0.70), (math.radians(-35), 0.0, math.radians(180)), 0.6, 20)
    bpy.ops.object.light_add(type="SUN", location=(0.4, 0.5, 1.2))
    sun = bpy.context.active_object
    sun.name = "sun"
    sun.rotation_euler = Euler((math.radians(-48), math.radians(10), math.radians(30)))
    sun.data.energy = 0.7
    sun.data.angle = math.radians(12)
    return sun


def add_camera(name, location, target, lens=50):
    bpy.ops.object.camera_add(location=location)
    cam = bpy.context.active_object
    cam.name = name
    cam.data.lens = lens
    cam.data.clip_start = 0.01
    cam.data.clip_end = 20.0
    direction = Vector(target) - Vector(location)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def load_machine():
    with open(MANIFEST, encoding="utf-8") as f:
        manifest = json.load(f)
    objects = {}
    mats = {k: make_material(f"mat_{k}", v, roughness=0.48 if k == "gate_shutter" else 0.64)
            for k, v in MATTE.items()}
    for item in manifest:
        label = item["label"]
        obj = import_stl(os.path.join(STL_DIR, item["file"]), label)
        obj.data.materials.clear()
        obj.data.materials.append(mats[label])
        objects[label] = obj

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    tt_root = bpy.context.active_object
    tt_root.name = "turntable_root"
    for label in ("turntable", "liner_tray"):
        objects[label].parent = tt_root

    pivot = GATE_PIVOT_MM * MM
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=pivot)
    gate_root = bpy.context.active_object
    gate_root.name = "gate_root"
    gate = objects["gate_shutter"]
    gate.parent = gate_root
    gate.location = gate.location - pivot
    return objects, tt_root, gate_root


def set_pose(objects, tt_root, gate_root, rot_tt=0.0, gate_open=0.0, explode=False):
    tt_root.rotation_euler = Euler((0.0, 0.0, math.radians(rot_tt)))
    # Positive Z rotation swings the shutter outward, matching render_v2.py.
    gate_root.rotation_euler = Euler((0.0, 0.0, math.radians(gate_open)))
    for label, obj in objects.items():
        z = (EXPLODE_Z_MM.get(label, 0) * MM) if explode else 0.0
        if obj.parent is None:
            obj.location.z = z
        elif obj.parent == gate_root:
            obj.location = -(GATE_PIVOT_MM * MM)
            obj.location.z = z
        elif obj.parent == tt_root:
            obj.location = (0.0, 0.0, z)


def look_at(cam, location, target):
    cam.location = Vector(location)
    direction = Vector(target) - Vector(location)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_still(scene, cam, path):
    scene.camera = cam
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("WROTE", path, os.path.getsize(path))


def render_stills():
    scene = reset_scene()
    objects, tt_root, gate_root = load_machine()
    add_ground()
    add_lights()

    shots = [
        ("machine_iso_front_right.png",
         dict(rot_tt=0, gate_open=0, explode=False),
         (0.78, 0.98, 0.50), (0.0, 0.02, 0.13), 45),
        ("machine_front_gate_closed.png",
         dict(rot_tt=0, gate_open=0, explode=False),
         (0.02, 1.12, 0.28), (0.0, 0.08, 0.13), 50),
        ("machine_front_gate_open.png",
         dict(rot_tt=0, gate_open=GATE_OPEN_DEG, explode=False),
         (0.32, 1.08, 0.30), (0.0, 0.10, 0.12), 48),
        ("machine_exploded.png",
         dict(rot_tt=0, gate_open=0, explode=True),
         (0.95, 1.12, 0.72), (0.0, 0.00, 0.32), 40),
        ("machine_top_service.png",
         dict(rot_tt=0, gate_open=0, explode=False),
         (0.14, 0.22, 1.05), (0.0, 0.00, 0.24), 45),
    ]
    for fname, pose, loc, tgt, lens in shots:
        set_pose(objects, tt_root, gate_root, **pose)
        cam = add_camera("cam_" + fname, loc, tgt, lens)
        render_still(scene, cam, os.path.join(OUT_DIR, fname))
        bpy.data.objects.remove(cam, do_unlink=True)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def render_video_frames(frame_dir):
    os.makedirs(frame_dir, exist_ok=True)
    scene = reset_scene()
    objects, tt_root, gate_root = load_machine()
    add_ground()
    add_lights()
    cam = add_camera("anim_cam", (0.90, 1.15, 0.58), (0.0, 0.04, 0.13), 45)
    scene.camera = cam

    fps = 12
    duration = 12.0
    nframes = int(duration * fps)
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = nframes

    for i in range(nframes):
        t = i / fps
        # 0-2s hold closed; 2-4s gate opens; 4-8s turntable 120 deg with gate open
        # so the tray is visible through the opening; 8-10s gate closes; 10-12s hold.
        if t < 2.0:
            gate = 0.0
            rot = 0.0
        elif t < 4.0:
            gate = GATE_OPEN_DEG * ease((t - 2.0) / 2.0)
            rot = 0.0
        elif t < 8.0:
            gate = GATE_OPEN_DEG
            rot = 120.0 * ease((t - 4.0) / 4.0)
        elif t < 10.0:
            gate = GATE_OPEN_DEG * (1.0 - ease((t - 8.0) / 2.0))
            rot = 120.0
        else:
            gate = 0.0
            rot = 120.0
        set_pose(objects, tt_root, gate_root, rot_tt=rot, gate_open=gate, explode=False)

        # Slow camera drift, no sudden moves.
        ang = math.radians(38.0 + 10.0 * ease(t / duration))
        radius = 1.22
        loc = (radius * math.sin(ang), radius * math.cos(ang), 0.50 + 0.03 * math.sin(t * 0.4))
        look_at(cam, loc, (0.0, 0.05, 0.13))

        scene.frame_set(i + 1)
        scene.render.filepath = os.path.join(frame_dir, f"frame_{i:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("FRAME", i + 1, "/", nframes)
    return nframes


def main():
    mode = sys.argv[-1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        render_stills()
    elif mode == "video":
        frame_dir = os.path.join(OUT_DIR, "_frames")
        render_video_frames(frame_dir)
    elif mode == "test":
        scene = reset_scene()
        objects, tt_root, gate_root = load_machine()
        add_ground()
        add_lights()
        set_pose(objects, tt_root, gate_root)
        cam = add_camera("test_cam", (0.95, 1.20, 0.62), (0.0, 0.02, 0.13), 45)
        render_still(scene, cam, os.path.join(OUT_DIR, "_test_iso.png"))
    else:
        raise SystemExit(f"unknown mode {mode}")


if __name__ == "__main__":
    main()
