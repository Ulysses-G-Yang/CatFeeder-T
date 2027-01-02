# -*- coding: utf-8 -*-
"""CatFeeder-T v2 - studio promo stills rendered with Cycles (CPU + OpenImageDenoise).

Honest model renders: the checked assembly meshes in
  /workspace/repos/CatFeeder-T/3d/freecad/asm_stl/*.stl
are imported unchanged (mm -> m via 0.001 scale). Only shading settings
(smooth-by-angle normals, materials, lights, camera) are added. No remeshing,
no bevel modifiers, no invented parts. There is no physical prototype.

Usage (headless):
  blender -b --factory-startup -P render_promo_cycles.py -- --preview --shot all
  blender -b --factory-startup -P render_promo_cycles.py -- --final   --shot hero

Options after "--":
  --preview            640x360, 16 samples  -> ./preview/
  --final              1920x1080, 80 samples -> ./            (default)
  --shot NAME          hero | detail | exploded | all         (default all)
  --samples N          override sample count
  --threads N          CPU threads (default 8)
  --blend              also save the scene as ./preview|./ <shot>.blend for inspection
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

# --------------------------------------------------------------------------- paths
REPO = "/workspace/repos/CatFeeder-T"
ROOT = os.path.join(REPO, "3d", "freecad")
STL_DIR = os.path.join(ROOT, "asm_stl")
MANIFEST = os.path.join(ROOT, "manifest.json")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
PREVIEW_DIR = os.path.join(OUT_DIR, "preview")

# --------------------------------------------------------------------------- model constants
MM = 0.001  # assembly STLs are in millimetres

# Gate pivot (eye-lug on the base pivot post), same as 3d/render_promo/render_promo.py.
GATE_PIVOT_MM = Vector((
    181.5 * math.cos(math.radians(112.0)),
    181.5 * math.sin(math.radians(112.0)),
    0.0,
))
GATE_OPEN_DEG = 42.0  # documented outward swing (assembly.md step 10)

SHOT_FILES = {
    "hero": "01_hero_studio.png",
    "detail": "02_detail_bowl_rfid.png",
    "exploded": "03_exploded_overview.png",
}

# --------------------------------------------------------------------------- materials
# Linear-space base colours (Principled BSDF). name: (rgb, roughness, extra)
PAL = {
    # warm off-white shell
    "shell_white": dict(rgb=(0.62, 0.585, 0.53), rough=0.46, spec=0.42, coat=0.0),
    # soft stone (slightly deeper, warm grey) for the lower shell band
    "shell_stone": dict(rgb=(0.34, 0.318, 0.285), rough=0.50, spec=0.40, coat=0.0),
    # hopper: off-white, a touch cooler/satin (food-grade PETG)
    "hopper": dict(rgb=(0.60, 0.585, 0.55), rough=0.38, spec=0.45, coat=0.0),
    # charcoal / slate accents
    "charcoal": dict(rgb=(0.030, 0.032, 0.035), rough=0.50, spec=0.45, coat=0.0),
    "slate": dict(rgb=(0.085, 0.092, 0.100), rough=0.44, spec=0.45, coat=0.0),
    # internal / electronics parts - dark matte
    "dark_matte": dict(rgb=(0.045, 0.047, 0.052), rough=0.62, spec=0.35, coat=0.0),
    "graphite": dict(rgb=(0.13, 0.135, 0.14), rough=0.55, spec=0.38, coat=0.0),
    # food-contact liner tray: clean satin light PETG
    "tray_satin": dict(rgb=(0.66, 0.66, 0.645), rough=0.28, spec=0.50, coat=0.0),
    # refined accent for the feeding gate: deep terracotta / brick, satin with light coat
    "gate_accent": dict(rgb=(0.17, 0.019, 0.011), rough=0.36, spec=0.45, coat=0.10),
}

PART_MAT = {
    "base": "charcoal",
    "float_plate": "dark_matte",
    "pinion_n20": "graphite",
    "turntable": "slate",
    "liner_tray": "tray_satin",
    "plate_top": "graphite",
    "plate_bottom": "graphite",
    "chute_v2": "graphite",
    "service_deck": "dark_matte",
    "hopper_v2": "hopper",
    "hopper_lid_v2": "slate",
    "dome_lower": "shell_stone",
    "dome_upper": "shell_white",
    "gate_shutter": "gate_accent",
    "gate_bracket": "dark_matte",
    "pcb_mount_v2": "dark_matte",
    "rotor": "graphite",
}

# --------------------------------------------------------------------------- exploded layout
# Vertical explode in assembly order (assembly.md section 4), bottom -> top, split into the
# design's two real modules at the dome parting line (z ~152 mm):
#   "lower" feeding module : base, drive (float plate / pinion / PCB mount), turntable,
#                            liner tray, dome_lower + gate
#   "upper" dispensing module: chute, rotor sandwich, service deck, hopper, dome_upper, lid
# Within a module every tier is lifted straight up so its lowest point clears the tier
# below by the given gap. Parts inside one tier keep their true relative positions.
# With EXPLODE_LAYOUT = "column" the upper module is lifted as a block and slid
# sideways (perpendicular to the exploded camera's view) so the wide dome shells never
# hide the parts underneath and the composition fills a 16:9 frame. "column" stacks
# everything on one vertical axis instead.
EXPLODE_LAYOUT = "column"
EXPLODE_CAM_AZ = 32.0      # exploded camera azimuth (deg from +Y toward +X)
EXPLODE_CAM_EL = 24.0
UPPER_SHIFT_MM = 430.0     # horizontal slide of the upper module (screen-right)
UPPER_START_MM = 150.0     # world z of the upper module's lowest point
EXPLODE_TIERS = [  # (parts, gap below this tier in mm, module)
    (["base"], 0.0, "lower"),
    (["pcb_mount_v2", "float_plate", "pinion_n20"], 24.0, "lower"),
    (["turntable"], 30.0, "lower"),
    (["liner_tray"], 45.0, "lower"),
    # wide ring above the 216 mm tray: the gap keeps the cups readable from above
    (["dome_lower", "gate_shutter", "gate_bracket"], 105.0, "lower"),
    (["chute_v2"], 0.0, "upper"),
    (["plate_bottom"], 16.0, "upper"),
    (["rotor"], 16.0, "upper"),
    (["plate_top"], 16.0, "upper"),
    (["service_deck"], 22.0, "upper"),
    (["hopper_v2"], 26.0, "upper"),
    # wide dome above the narrower hopper
    (["dome_upper"], 95.0, "upper"),
    (["hopper_lid_v2"], 34.0, "upper"),
]
# tier top override (mm): the base's thin 160 mm gate-pivot post sits outside every other
# part's footprint (r = 181.5 mm), so stack on the base rim instead of the post tip.
EXPLODE_TOP_OVERRIDE_MM = {"base": 52.0}
EXPLODE_NUDGE_MM = {
    "gate_shutter": (0.0, 75.0, 0.0),   # pull the gate straight out of its opening (+Y)
}
EXPLODE_MM = {}  # filled by compute_explode()


# =========================================================================== CLI
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="render_promo_cycles.py")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--preview", action="store_true")
    g.add_argument("--final", action="store_true")
    p.add_argument("--shot", default="all", choices=["hero", "detail", "exploded", "all"])
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--threads", type=int, default=8)
    p.add_argument("--blend", action="store_true")
    return p.parse_args(argv)


# =========================================================================== scene / render
def reset_scene(preview, samples, threads):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = (640, 360) if preview else (1920, 1080)
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    r.film_transparent = False
    r.threads_mode = "FIXED"
    r.threads = threads
    r.use_persistent_data = True

    c = scene.cycles
    c.device = "CPU"
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05 if preview else 0.02
    c.adaptive_min_samples = 0
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.max_bounces = 6
    c.diffuse_bounces = 3
    c.glossy_bounces = 3
    c.transmission_bounces = 4
    c.volume_bounces = 0
    c.transparent_max_bounces = 8
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.blur_glossy = 0.5
    c.sample_clamp_indirect = 8.0
    c.use_light_tree = True
    c.film_exposure = 1.0
    c.pixel_filter_type = "BLACKMAN_HARRIS"
    c.filter_width = 1.5
    c.seed = 7

    vs = scene.view_settings
    scene.display_settings.display_device = "sRGB"
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.0
    vs.gamma = 1.0

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.62, 0.63, 0.65, 1.0)
    bg.inputs[1].default_value = 0.03  # faint neutral ambience only; studio lights do the work
    return scene


# =========================================================================== materials
def make_pbr(name, rgb, rough, spec=0.45, coat=0.0, bump_strength=0.035, rough_var=0.05,
             noise_scale=900.0):
    """Principled BSDF satin plastic with a very subtle procedural micro-roughness/bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Specular IOR Level"].default_value = spec
    bsdf.inputs["IOR"].default_value = 1.57  # PETG
    if coat > 0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.22

    tc = nodes.new("ShaderNodeTexCoord")
    # fine grain (~1 mm) micro texture like a bead-blasted / satin moulding
    n1 = nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = noise_scale
    n1.inputs["Detail"].default_value = 3.0
    n1.inputs["Roughness"].default_value = 0.55
    links.new(tc.outputs["Object"], n1.inputs["Vector"])
    # broad, low-frequency roughness drift so large panels don't look CG-uniform
    n2 = nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 6.0
    n2.inputs["Detail"].default_value = 2.0
    links.new(tc.outputs["Object"], n2.inputs["Vector"])

    mr = nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 0.7
    mr.inputs["To Min"].default_value = max(0.0, rough - rough_var)
    mr.inputs["To Max"].default_value = min(1.0, rough + rough_var)
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.35
    links.new(n2.outputs["Fac"], mix.inputs["A"])
    links.new(n1.outputs["Fac"], mix.inputs["B"])
    links.new(mix.outputs["Result"], mr.inputs["Value"])
    links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.0002
    links.new(n1.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if coat > 0:
        links.new(bump.outputs["Normal"], bsdf.inputs["Coat Normal"])
    return mat


def build_materials():
    return {k: make_pbr(f"mat_{k}", v["rgb"], v["rough"], v["spec"], v["coat"])
            for k, v in PAL.items()}


# =========================================================================== machine
def import_stl(path, name):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    created = [o for o in bpy.data.objects if o not in before]
    if not created:
        raise RuntimeError(f"STL import created no object: {path}")
    obj = created[0]
    obj.name = name
    obj.data.name = name
    # Exact mm -> m: bake 0.001 into the mesh data (uniform scale, shape unchanged).
    obj.data.transform(Matrix.Scale(MM, 4))
    obj.scale = (1.0, 1.0, 1.0)
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    # Shading only: smooth normals split at hard edges (>32 deg), no topology change.
    obj.data.shade_smooth()
    obj.data.set_sharp_from_angle(angle=math.radians(32.0))
    obj.select_set(False)
    return obj


def load_machine():
    with open(MANIFEST, encoding="utf-8") as f:
        manifest = json.load(f)
    mats = build_materials()
    objects = {}
    for item in manifest:
        label = item["label"]
        obj = import_stl(os.path.join(STL_DIR, item["file"]), label)
        obj.data.materials.clear()
        obj.data.materials.append(mats[PART_MAT[label]])
        objects[label] = obj
    missing = set(PART_MAT) - set(objects)
    if missing:
        raise RuntimeError(f"manifest missing parts: {missing}")

    # Gate pivot empty (rotates the shutter about its eye-lug axis, vertical +Z).
    pivot = GATE_PIVOT_MM * MM
    gate_root = bpy.data.objects.new("gate_root", None)
    bpy.context.scene.collection.objects.link(gate_root)
    gate_root.location = pivot
    gate = objects["gate_shutter"]
    gate.parent = gate_root
    gate.location = -pivot
    return objects, gate_root


def set_pose(objects, gate_root, gate_open=0.0, explode=False):
    pivot = GATE_PIVOT_MM * MM
    gate_root.location = pivot
    # Positive Z rotation swings the shutter outward (matches render_promo.py / render_v2.py).
    gate_root.rotation_euler = Euler((0.0, 0.0, math.radians(gate_open)))
    for label, obj in objects.items():
        off = Vector(EXPLODE_MM.get(label, (0, 0, 0))) * MM if explode else Vector((0, 0, 0))
        if obj.parent == gate_root:
            gate_root.location = pivot + off
            obj.location = -pivot
        else:
            obj.location = off
    bpy.context.view_layer.update()


def machine_points(objects, labels=None):
    """World-space vertex cloud (N,3) of the given parts (for bbox-based framing)."""
    pts = []
    for label, obj in objects.items():
        if labels is not None and label not in labels:
            continue
        me = obj.data
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(obj.matrix_world)
        pts.append(co @ mw[:3, :3].T + mw[:3, 3])
    return np.concatenate(pts, axis=0)


def compute_explode(objects, layout=None):
    """Fill EXPLODE_MM from the true mesh bounds (assembled pose)."""
    layout = layout or EXPLODE_LAYOUT
    zr = {}
    for label, obj in objects.items():
        co = np.empty(len(obj.data.vertices) * 3)
        obj.data.vertices.foreach_get("co", co)
        z = co[2::3] / MM
        zr[label] = (float(z.min()), float(z.max()))
    a = math.radians(EXPLODE_CAM_AZ)
    screen_right = Vector((-math.cos(a), math.sin(a), 0.0))
    prev_top = {}
    last_top = None
    for tier, gap, module in EXPLODE_TIERS:
        lo = min(zr[l][0] for l in tier)
        hi = max(EXPLODE_TOP_OVERRIDE_MM.get(l, zr[l][1]) for l in tier)
        shift = Vector((0.0, 0.0, 0.0))
        if layout == "staggered":
            if module not in prev_top:
                lift = 0.0 if module == "lower" else UPPER_START_MM - lo
            else:
                lift = max(0.0, prev_top[module] + gap - lo)
            if module == "upper":
                shift = screen_right * UPPER_SHIFT_MM
            prev_top[module] = hi + lift
        else:  # single column
            g = gap if gap > 0 or last_top is None else 30.0
            lift = 0.0 if last_top is None else max(0.0, last_top + g - lo)
            last_top = hi + lift
        for l in tier:
            nx, ny, nz = EXPLODE_NUDGE_MM.get(l, (0.0, 0.0, 0.0))
            EXPLODE_MM[l] = (shift.x + nx, shift.y + ny, lift + nz)
    print("  explode offsets (mm):",
          {k: tuple(round(c) for c in v) for k, v in EXPLODE_MM.items()})
    return EXPLODE_MM


# =========================================================================== studio
def build_cyclorama(name="cyclorama", wall_dist=1.6, radius=1.1, height=5.0, width=14.0,
                    front=8.0, segs=64):
    """Seamless floor-to-wall sweep. Local frame: camera side = +Y, wall at -Y."""
    prof = []  # (y, z)
    prof.append((front, 0.0))
    prof.append((0.0, 0.0))
    y0 = -(wall_dist - radius)  # start of curve
    prof.append((y0, 0.0))
    for i in range(1, segs + 1):
        a = (math.pi / 2) * i / segs
        prof.append((y0 - radius * math.sin(a), radius * (1 - math.cos(a))))
    prof.append((-wall_dist, height))
    nx = 2
    verts, faces = [], []
    for (y, z) in prof:
        for j in range(nx):
            x = -width / 2 + width * j / (nx - 1)
            verts.append((x, y, z))
    for i in range(len(prof) - 1):
        a, b = i * nx, (i + 1) * nx
        faces.append((a, a + 1, b + 1, b))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.shade_smooth()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)

    mat = bpy.data.materials.new("mat_cyc")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.62, 0.625, 0.635, 1.0)  # neutral light grey
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Specular IOR Level"].default_value = 0.15
    me.materials.append(mat)
    # A tiny lift avoids z-fighting with the base's z=0 footprint; keep it sub-mm so
    # the feeder never reads as floating.
    obj.location.z = -0.0002
    return obj


def add_area(name, size, energy, color, spread_deg=180.0, size_y=None):
    ld = bpy.data.lights.new(name, "AREA")
    if size_y is None:
        ld.shape = "SQUARE"
        ld.size = size
    else:
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y
    ld.energy = energy
    ld.color = color
    ld.spread = math.radians(spread_deg)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def aim(obj, location, target):
    obj.location = Vector(location)
    d = Vector(target) - Vector(location)
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def sph(az_deg, el_deg, dist, center=(0, 0, 0)):
    """Azimuth measured from +Y (front) toward +X (right)."""
    a, e = math.radians(az_deg), math.radians(el_deg)
    c = Vector(center)
    return c + Vector((dist * math.sin(a) * math.cos(e), dist * math.cos(a) * math.cos(e),
                       dist * math.sin(e)))


class Studio:
    def __init__(self):
        self.cyc = build_cyclorama()
        self.key = add_area("key_warm", 1.1, 30.0, (1.0, 0.90, 0.80), size_y=0.8)
        self.fill = add_area("fill_cool", 1.6, 6.0, (0.82, 0.90, 1.0), size_y=1.2)
        self.rim = add_area("rim_crisp", 0.30, 22.0, (1.0, 0.98, 0.96), spread_deg=60.0,
                            size_y=1.2)
        self.top = add_area("top_soft", 1.4, 5.0, (1.0, 0.98, 0.95), size_y=1.4)
        # broad soft source high above/behind the camera that washes the sweep evenly;
        # its falloff toward the top of the wall gives the light-grey gradient.
        self.bg = add_area("sweep_wash", 3.0, 40.0, (1.0, 1.0, 1.0), size_y=2.0)
        # optional frontal card that throws light into the feeding opening (detail shot)
        self.card = add_area("front_card", 0.6, 0.0, (1.0, 0.96, 0.92), spread_deg=90.0)

    def orient(self, cam_az, center, scale=1.0, card=0.0, card_target=None, key_el=42.0):
        """Place the cyc and lights relative to the camera azimuth so every shot gets the
        same photographic lighting ratio (key camera-right-ish, fill camera-left, rim behind)."""
        self.cyc.rotation_euler = Euler((0.0, 0.0, -math.radians(cam_az)))
        c = Vector(center)
        s = scale
        aim(self.key, sph(cam_az + 50.0, key_el, 1.45 * s, c), c + Vector((0, 0, -0.02)))
        aim(self.fill, sph(cam_az - 65.0, 16.0, 1.8 * s, c), c)
        aim(self.rim, sph(cam_az + 155.0, 40.0, 1.0 * s, c), c + Vector((0, 0, 0.08 * s)))
        aim(self.top, c + Vector((0.0, 0.0, 1.3 * s)), c)
        # sweep wash: high behind the camera, aimed at the cyc curve behind the product
        back = sph(cam_az + 180.0, 0.0, 1.0, (0, 0, 0)) - Vector((0, 0, 0))
        aim(self.bg, sph(cam_az, 55.0, 2.6 * s, c), Vector((back.x * 1.5, back.y * 1.5, 0.25)))
        self.card.data.energy = card
        if card > 0 and card_target is not None:
            t = Vector(card_target)
            aim(self.card, sph(cam_az - 8.0, 34.0, 0.75, t), t)


# =========================================================================== camera framing
def make_camera(name, lens, sensor=36.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = sensor
    cd.clip_start = 0.02
    cd.clip_end = 30.0
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def project(cam, pts, aspect):
    """Return NDC (x,y in -1..1) and depth for world points."""
    mi = np.array(cam.matrix_world.inverted())
    pc = pts @ mi[:3, :3].T + mi[:3, 3]
    depth = -pc[:, 2]
    tx = cam.data.sensor_width / (2.0 * cam.data.lens)
    x = (pc[:, 0] / depth) / tx
    y = (pc[:, 1] / depth) / (tx / aspect)
    return x, y, depth


def frame_camera(cam, pts, az_deg, el_deg, frac_w, frac_h, aspect=16 / 9,
                 center_bias=(0.0, 0.0), iters=40):
    """Aim the camera from (az, el) so the point cloud occupies at most frac_w of the frame
    width and frac_h of the frame height, centred (+ bias in NDC units)."""
    target = Vector(pts.mean(axis=0))
    direction = sph(az_deg, el_deg, 1.0) - Vector((0, 0, 0))
    direction.normalize()
    dist = 1.5
    rot = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.rotation_euler = rot
    right = rot.to_matrix() @ Vector((1, 0, 0))
    up = rot.to_matrix() @ Vector((0, 1, 0))
    tx = cam.data.sensor_width / (2.0 * cam.data.lens)
    ty = tx / aspect
    for _ in range(iters):
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        x, y, depth = project(cam, pts, aspect)
        wx = (x.max() - x.min()) / 2.0
        wy = (y.max() - y.min()) / 2.0
        cx = (x.max() + x.min()) / 2.0 - center_bias[0]
        cy = (y.max() + y.min()) / 2.0 - center_bias[1]
        dm = float(np.median(depth))
        target += right * (cx * tx * dm) + up * (cy * ty * dm)
        s = max(wx / frac_w, wy / frac_h)
        dist *= 1.0 + 0.85 * (s - 1.0)
    cam.location = target + direction * dist
    bpy.context.view_layer.update()
    x, y, depth = project(cam, pts, aspect)
    print(f"  framing: x[{x.min():+.3f},{x.max():+.3f}] y[{y.min():+.3f},{y.max():+.3f}] "
          f"dist={dist:.3f} m target=({target.x:.3f},{target.y:.3f},{target.z:.3f})")
    return target, dist


# =========================================================================== shots
def shot_hero(scene, objects, gate_root, studio, cam):
    scene.view_settings.exposure = 0.0
    set_pose(objects, gate_root, gate_open=0.0, explode=False)
    pts = machine_points(objects)
    az, el = 28.0, 17.0
    cam.data.lens = 70.0
    target, dist = frame_camera(cam, pts, az, el, frac_w=0.66, frac_h=0.82,
                                center_bias=(0.0, -0.03))
    studio.orient(az, (0.0, 0.0, 0.14))
    cam.data.dof.use_dof = False


def shot_detail(scene, objects, gate_root, studio, cam):
    set_pose(objects, gate_root, gate_open=GATE_OPEN_DEG, explode=False)
    # Close 3/4 on the feeding opening (where the 125 kHz RFID antenna reads the collar
    # tag): the open gate, the liner-tray cup parked behind it, the sill and the lower
    # dome. Camera on the gate's free-edge side so the door does not block the opening.
    az, el = 16.0, 13.0
    cam.data.lens = 85.0
    pts = machine_points(objects)
    frame_camera(cam, pts, az, el, frac_w=0.86, frac_h=0.92, center_bias=(0.0, -0.02))
    scene.view_settings.exposure = -0.45
    opening = Vector((0.0, 0.13, 0.08))
    studio.orient(az, (0.0, 0.08, 0.11), card=0.0, card_target=opening, key_el=34.0)
    # small soft source just outside the feeding opening, aimed inward so the
    # liner-tray cups inside the tunnel read instead of falling to black
    slot = add_area("slot_fill", 0.08, 6.0, (1.0, 0.97, 0.93), size_y=0.06)
    aim(slot, (-0.10, 0.36, 0.11), (-0.05, 0.02, 0.075))
    slot.data.energy = 0.0
    inner = bpy.data.lights.new("inner_fill", "POINT")
    inner.energy = 0.35
    inner.color = (1.0, 0.97, 0.93)
    inner.shadow_soft_size = 0.02
    iob = bpy.data.objects.new("inner_fill", inner)
    bpy.context.scene.collection.objects.link(iob)
    iob.location = (-0.03, 0.125, 0.112)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (cam.location - Vector((0.0, 0.17, 0.10))).length
    cam.data.dof.aperture_fstop = 8.0


def shot_exploded(scene, objects, gate_root, studio, cam):
    scene.view_settings.exposure = 0.0
    set_pose(objects, gate_root, gate_open=0.0, explode=True)
    pts = machine_points(objects)
    az, el = EXPLODE_CAM_AZ, EXPLODE_CAM_EL
    cam.data.lens = 50.0
    frame_camera(cam, pts, az, el, frac_w=0.84, frac_h=0.84, center_bias=(0.0, -0.01))
    c = pts.mean(axis=0)
    studio.orient(az, (float(c[0]), float(c[1]), float(c[2])), scale=1.35)
    cam.data.dof.use_dof = False


SHOTS = {"hero": shot_hero, "detail": shot_detail, "exploded": shot_exploded}


# =========================================================================== main
def main():
    args = parse_args()
    preview = bool(args.preview)
    samples = args.samples or (16 if preview else 80)
    out_dir = PREVIEW_DIR if preview else OUT_DIR
    os.makedirs(out_dir, exist_ok=True)

    scene = reset_scene(preview, samples, args.threads)
    objects, gate_root = load_machine()
    compute_explode(objects)
    studio = Studio()
    cam = make_camera("promo_cam", 50.0)
    scene.camera = cam

    names = ["hero", "detail", "exploded"] if args.shot == "all" else [args.shot]
    for name in names:
        print(f"=== shot {name} ({'preview' if preview else 'final'}, {samples} spp)")
        SHOTS[name](scene, objects, gate_root, studio, cam)
        path = os.path.join(out_dir, SHOT_FILES[name])
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print("WROTE", path, os.path.getsize(path))
        if args.blend:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{name}.blend"),
                                        copy=True)


if __name__ == "__main__":
    main()
