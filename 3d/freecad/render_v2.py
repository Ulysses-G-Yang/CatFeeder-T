# -*- coding: utf-8 -*-
"""CatFeeder-T 离线渲染（FreeCAD python + numpy z-buffer，无第三方依赖）。
读 asm_stl/*.stl + manifest.json（机器坐标），输出 8 张 PNG：
4 视角 + 爆炸图 + 转盘运动 3 帧（0/20/40，第 3 帧门开 44°）。"""
import os
import sys
import json
import struct
import zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STL_DIR = os.path.join(HERE, "asm_stl")
OUT_DIR = os.path.join(HERE, "render")
os.makedirs(OUT_DIR, exist_ok=True)
W, H = 1600, 1100


def read_stl(path):
    data = np.fromfile(path, dtype=np.uint8)
    n = int(np.frombuffer(data[80:84].tobytes(), dtype="<u4")[0])
    dt = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("a", "<u2")])
    tris = np.frombuffer(data[84:84 + n * 50].tobytes(), dtype=dt)
    return tris["v"].astype(np.float64)


def rot_z(v, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return v @ r.T


def rot_x_local(v, pivot, deg):
    """绕过 pivot 的竖直轴旋转（门摆动用，枢轴 az112 r181.5）。"""
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    w = v - pivot
    x, y = w[:, 0], w[:, 1]
    nx = c * x - s * y
    ny = s * x + c * y
    out = w.copy()
    out[:, 0], out[:, 1] = nx, ny
    return out + pivot


def load(rot_tt=0.0, gate_open=0.0, explode=False):
    with open(os.path.join(HERE, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    EXP = {"hopper_lid_v2": 260, "hopper_v2": 150, "dome_upper": 105, "service_deck": 55,
           "plate_top": 35, "rotor": 25, "plate_bottom": 15, "chute_v2": 40,
           "dome_lower": 0, "gate_shutter": 70, "gate_bracket": 0,
           "liner_tray": 65, "turntable": 45, "pinion_n20": 10, "float_plate": 0,
           "pcb_mount_v2": 0, "base": 0}
    parts = []
    for it in manifest:
        v = read_stl(os.path.join(STL_DIR, it["file"]))
        if it["label"] in ("turntable", "liner_tray"):
            v = rot_z(v, rot_tt)
        if it["label"] == "gate_shutter" and gate_open:
            piv = np.array([181.5 * np.cos(np.radians(112.0)),
                            181.5 * np.sin(np.radians(112.0)), 0.0])
            v = rot_x_local(v.reshape(-1, 3), piv, -gate_open).reshape(v.shape)
        if explode:
            v = v + np.array([0, 0, EXP.get(it["label"], 0)])
        parts.append((v, np.array(it["rgb"], float)))
    return parts


def render_rgb(parts, eye_dir, fname, target=(0, 0, 100)):
    d = np.array(eye_dir, float)
    d /= np.linalg.norm(d)
    f = -d
    up = np.array([0.0, 0.0, 1.0])
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    tgt = np.array(target, float)
    allv = np.vstack([v.reshape(-1, 3) for v, _ in parts]) - tgt
    xc, yc = allv @ r, allv @ u
    S = 0.94 * min(W / max(xc.max() - xc.min(), 1e-9), H / max(yc.max() - yc.min(), 1e-9))
    zbuf = np.full((H, W), np.inf)
    img = np.zeros((H, W, 3))
    grad = np.linspace(252.0, 238.0, H)
    img[:, :, 0] = grad[:, None]
    img[:, :, 1] = grad[:, None]
    img[:, :, 2] = grad[:, None]
    L = np.array([0.45, -0.35, 0.82])
    L /= np.linalg.norm(L)
    for v, rgb in parts:
        tris = (v - tgt) @ np.column_stack([r, u, f])
        p0, p1, p2 = tris[:, 0], tris[:, 1], tris[:, 2]
        nor = np.cross(p1 - p0, p2 - p0)
        ln = np.linalg.norm(nor, axis=1)
        ok = ln > 1e-12
        shade = np.zeros((len(ln), 3))
        sh1 = np.zeros(len(ln))
        sh1[ok] = np.abs(nor[ok] @ L) / ln[ok]
        px = ((p0[:, 0] + p1[:, 0] + p2[:, 0]) / 3 - xc.mean()) * S + W / 2
        py = ((p0[:, 1] + p1[:, 1] + p2[:, 1]) / 3 - yc.mean()) * S + H / 2
        pz = (p0[:, 2] + p1[:, 2] + p2[:, 2]) / 3
        ix = np.clip(px.astype(int), 0, W - 1)
        iy = np.clip(H - 1 - py.astype(int), 0, H - 1)
        order = np.argsort(-pz)
        col = np.array(rgb) * (0.45 + 0.6 * sh1[:, None])
        for k in order:
            if pz[k] < zbuf[iy[k], ix[k]]:
                zbuf[iy[k], ix[k]] = pz[k]
                img[iy[k], ix[k]] = col[k]
    buf = (np.clip(img, 0, 255)).astype(np.uint8)
    raw = b"".join(b"\x00" + buf[y].tobytes() for y in range(H))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6))
           + chunk(b"IEND", b""))
    with open(os.path.join(OUT_DIR, fname), "wb") as fp:
        fp.write(png)
    print("WROTE", fname, os.path.getsize(os.path.join(OUT_DIR, fname)))


def main():
    jobs = [
        ("front",        (0, 1, 0.25),        dict(), "machine_front.png"),
        ("iso_fr",       (0.7, 0.9, 0.55),    dict(), "machine_iso_front_right.png"),
        ("iso_fl",       (-0.7, 0.9, 0.55),   dict(), "machine_iso_front_left.png"),
        ("top",          (0.001, 0.001, 1.0), dict(), "machine_top.png"),
        ("exploded",     (0.75, 0.85, 0.6),   dict(explode=True), "machine_exploded_iso.png"),
        ("motion_0",     (0.7, 0.9, 0.55),    dict(rot_tt=0), "turntable_motion_0.png"),
        ("motion_20",    (0.7, 0.9, 0.55),    dict(rot_tt=20), "turntable_motion_20.png"),
        ("motion_40",    (0.7, 0.9, 0.55),    dict(rot_tt=40, gate_open=44), "turntable_motion_40_gateopen.png"),
    ]
    for name, eye, kw, fname in jobs:
        render_rgb(load(**kw), eye, fname)


main()
