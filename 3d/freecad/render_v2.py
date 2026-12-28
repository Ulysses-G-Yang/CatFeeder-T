# -*- coding: utf-8 -*-
"""CatFeeder-T v2 high-contrast solid-shaded offline renderer (pure numpy, no extra deps).
Reads asm_stl/*.stl + manifest.json in machine coordinates and outputs shaded PNGs
with proper triangle rasterization, z-buffer, studio 3-point lighting, and edge contrast."""
import json
import os
import struct
import sys
import zlib
import numpy as np

W, H = 1400, 960

PALETTE = {
    "base":         (132, 138, 148),
    "float_plate":  (196, 114, 110),
    "turntable":    (96,  178, 132),
    "liner_tray":   (238, 240, 236),
    "rotor":        (235, 158, 62),
    "plate_bottom": (222, 184, 116),
    "plate_top":    (222, 184, 116),
    "chute_v2":     (116, 176, 228),
    "service_deck": (166, 174, 188),
    "hopper_v2":    (216, 224, 236),
    "hopper_lid_v2":(192, 202, 218),
    "dome_lower":   (214, 222, 232),
    "dome_upper":   (234, 240, 247),
    "gate_shutter": (232, 118, 108),
    "gate_bracket": (122, 128, 140),
    "pinion_n20":   (238, 212, 88),
    "pcb_mount_v2": (136, 146, 162),
}


def read_stl(path):
    data = np.fromfile(path, dtype=np.uint8)
    n = int(np.frombuffer(data[80:84].tobytes(), dtype="<u4")[0])
    dt = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("a", "<u2")])
    tris = np.frombuffer(data[84:84 + n * 50].tobytes(), dtype=dt)
    return tris["v"].astype(np.float64)


def rot_z(v, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    r = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    return v @ r.T


def rot_pivot_z(v, pivot, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    w = v - pivot
    nx = c * w[:, 0] - s * w[:, 1]
    ny = s * w[:, 0] + c * w[:, 1]
    out = w.copy()
    out[:, 0], out[:, 1] = nx, ny
    return out + pivot


def load_parts(src_dir, rot_tt=0.0, gate_open=0.0, explode=False, hide=()):
    with open(os.path.join(src_dir, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    exp_z = {
        "hopper_lid_v2": 260, "hopper_v2": 165, "dome_upper": 115,
        "service_deck": 62, "plate_top": 42, "rotor": 30, "plate_bottom": 18,
        "chute_v2": 45, "dome_lower": 0, "gate_shutter": 65, "gate_bracket": 0,
        "liner_tray": 68, "turntable": 42, "pinion_n20": 14, "float_plate": 0,
        "pcb_mount_v2": 0, "base": 0,
    }
    hide_set = set(hide)
    stl_dir = os.path.join(src_dir, "asm_stl")
    parts = []
    for it in manifest:
        lbl = it["label"]
        if lbl in hide_set:
            continue
        v = read_stl(os.path.join(stl_dir, it["file"]))
        if lbl in ("turntable", "liner_tray") and rot_tt:
            v = rot_z(v, rot_tt)
        if lbl == "gate_shutter" and gate_open:
            piv = np.array([181.5 * np.cos(np.radians(112.0)),
                            181.5 * np.sin(np.radians(112.0)), 0.0])
            # 正向外摆：门板离开罩壁。旧脚本用负角，会把门扫进罩内。
            v = rot_pivot_z(v.reshape(-1, 3), piv, gate_open).reshape(v.shape)
        if explode:
            v = v + np.array([0.0, 0.0, float(exp_z.get(lbl, 0))])
        rgb = np.array(PALETTE.get(lbl, it["rgb"]), dtype=np.float64)
        parts.append((lbl, v, rgb))
    return parts


def write_png(path, img_u8):
    h, w, _ = img_u8.shape
    raw = b"".join(b"\x00" + img_u8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as fp:
        fp.write(png)


def render_shaded(parts, eye_dir, out_path, target=(0.0, 0.0, 105.0)):
    d = np.array(eye_dir, dtype=np.float64)
    d /= np.linalg.norm(d)
    f = -d  # camera look direction
    up = np.array([0.0, 0.0, 1.0])
    if abs(np.dot(f, up)) > 0.999:
        up = np.array([0.0, 1.0, 0.0])
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    tgt = np.array(target, dtype=np.float64)
    basis = np.column_stack([r, u, f])

    allv = np.vstack([v.reshape(-1, 3) for _, v, _ in parts]) - tgt
    xc = allv @ r
    yc = allv @ u
    cx = 0.5 * (xc.min() + xc.max())
    cy = 0.5 * (yc.min() + yc.max())
    span_x = max(xc.max() - xc.min(), 1e-6)
    span_y = max(yc.max() - yc.min(), 1e-6)
    scale = 0.88 * min(W / span_x, H / span_y)

    # Studio gradient background
    img = np.zeros((H, W, 3), dtype=np.float32)
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    img[:, :, 0] = 247.0 - 15.0 * t
    img[:, :, 1] = 249.0 - 14.0 * t
    img[:, :, 2] = 252.0 - 11.0 * t
    zbuf = np.full((H, W), np.inf, dtype=np.float32)
    pid_buf = np.full((H, W), -1, dtype=np.int16)

    # Lights in camera space: key (upper-right-front), fill (left), rim (top)
    L_key = np.array([0.52, 0.58, -0.63], dtype=np.float64)
    L_key /= np.linalg.norm(L_key)
    L_fill = np.array([-0.68, 0.25, -0.69], dtype=np.float64)
    L_fill /= np.linalg.norm(L_fill)
    V_dir = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    H_vec = L_key + V_dir
    H_vec /= np.linalg.norm(H_vec)

    for pid, (lbl, v, rgb) in enumerate(parts):
        tris = (v - tgt) @ basis
        p0, p1, p2 = tris[:, 0], tris[:, 1], tris[:, 2]
        nor = np.cross(p1 - p0, p2 - p0)
        ln = np.linalg.norm(nor, axis=1)
        valid = ln > 1e-9
        if not np.any(valid):
            continue
        p0, p1, p2 = p0[valid], p1[valid], p2[valid]
        nor = nor[valid] / ln[valid, None]

        # Flip normals facing away from camera (two-sided lighting for thin shells)
        flip = nor[:, 2] > 0
        nor[flip] = -nor[flip]

        ndot_k = np.maximum(0.0, -(nor @ L_key))
        ndot_f = np.maximum(0.0, -(nor @ L_fill))
        ndot_h = np.maximum(0.0, -(nor @ H_vec))
        spec = (ndot_h ** 28) * 34.0
        # Hemisphere ambient + key + fill
        hemi = 0.30 + 0.08 * (0.5 * (nor[:, 1] + 1.0))
        shade = hemi + 0.56 * ndot_k + 0.20 * ndot_f
        cols = np.clip(rgb[None, :] * shade[:, None] + spec[:, None], 0.0, 255.0).astype(np.float32)

        # Project to pixel coords
        sx0 = (p0[:, 0] - cx) * scale + W * 0.5
        sy0 = H * 0.5 - (p0[:, 1] - cy) * scale
        sz0 = p0[:, 2]
        sx1 = (p1[:, 0] - cx) * scale + W * 0.5
        sy1 = H * 0.5 - (p1[:, 1] - cy) * scale
        sz1 = p1[:, 2]
        sx2 = (p2[:, 0] - cx) * scale + W * 0.5
        sy2 = H * 0.5 - (p2[:, 1] - cy) * scale
        sz2 = p2[:, 2]

        area = (sx1 - sx0) * (sy2 - sy0) - (sx2 - sx0) * (sy1 - sy0)
        keep = np.abs(area) > 0.05
        if not np.any(keep):
            continue
        sx0, sy0, sz0 = sx0[keep], sy0[keep], sz0[keep]
        sx1, sy1, sz1 = sx1[keep], sy1[keep], sz1[keep]
        sx2, sy2, sz2 = sx2[keep], sy2[keep], sz2[keep]
        area = area[keep]
        cols = cols[keep]

        # Bounding boxes
        x_min = np.maximum(0, np.floor(np.minimum(np.minimum(sx0, sx1), sx2)).astype(np.int32))
        x_max = np.minimum(W - 1, np.ceil(np.maximum(np.maximum(sx0, sx1), sx2)).astype(np.int32))
        y_min = np.maximum(0, np.floor(np.minimum(np.minimum(sy0, sy1), sy2)).astype(np.int32))
        y_max = np.minimum(H - 1, np.ceil(np.maximum(np.maximum(sy0, sy1), sy2)).astype(np.int32))

        inv_a = 1.0 / area
        for i in range(len(area)):
            x0, x1 = x_min[i], x_max[i]
            y0, y1 = y_min[i], y_max[i]
            if x0 > x1 or y0 > y1:
                continue
            xs = np.arange(x0, x1 + 1, dtype=np.float64)[None, :] + 0.5
            ys = np.arange(y0, y1 + 1, dtype=np.float64)[:, None] + 0.5
            ax, ay = sx0[i], sy0[i]
            bx, by = sx1[i], sy1[i]
            cxp, cyp = sx2[i], sy2[i]
            w0 = ((bx - xs) * (cyp - ys) - (cxp - xs) * (by - ys)) * inv_a[i]
            w1 = ((cxp - xs) * (ay - ys) - (ax - xs) * (cyp - ys)) * inv_a[i]
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not np.any(inside):
                continue
            z = (w0 * sz0[i] + w1 * sz1[i] + w2 * sz2[i]).astype(np.float32)
            sub_z = zbuf[y0:y1 + 1, x0:x1 + 1]
            hit = inside & (z < sub_z)
            if np.any(hit):
                sub_z[hit] = z[hit]
                sub_img = img[y0:y1 + 1, x0:x1 + 1]
                sub_img[hit] = cols[i]
                pid_buf[y0:y1 + 1, x0:x1 + 1][hit] = pid

    # Crisp subtle silhouette & part-boundary darkening
    edge = np.zeros((H, W), dtype=bool)
    edge[:-1, :] |= (pid_buf[:-1, :] != pid_buf[1:, :]) & ((pid_buf[:-1, :] >= 0) | (pid_buf[1:, :] >= 0))
    edge[:, :-1] |= (pid_buf[:, :-1] != pid_buf[:, 1:]) & ((pid_buf[:, :-1] >= 0) | (pid_buf[:, 1:] >= 0))
    # Depth discontinuity edges within same part
    zf = np.where(np.isfinite(zbuf), zbuf, 0.0)
    valid_p = pid_buf >= 0
    dz_y = np.abs(zf[:-1, :] - zf[1:, :]) > 8.0
    dz_x = np.abs(zf[:, :-1] - zf[:, 1:]) > 8.0
    edge[:-1, :] |= dz_y & valid_p[:-1, :] & valid_p[1:, :]
    edge[:, :-1] |= dz_x & valid_p[:, :-1] & valid_p[:, 1:]
    img[edge] *= 0.62

    write_png(out_path, np.clip(img, 0, 255).astype(np.uint8))
    print("RENDERED", os.path.basename(out_path), os.path.getsize(out_path))


def main():
    src_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(src_dir, "render")
    os.makedirs(out_dir, exist_ok=True)
    jobs = [
        ("machine_iso_front_right.png",       (0.72, 0.90, 0.55), dict()),
        ("machine_exploded_iso.png",          (0.76, 0.86, 0.58), dict(explode=True), (0.0, 0.0, 185.0)),
        ("machine_top.png",                   (0.01, 0.05, 1.00), dict(hide=("dome_upper", "hopper_lid_v2", "hopper_v2", "service_deck", "plate_top", "rotor", "plate_bottom", "chute_v2")), (0.0, 0.0, 50.0)),
        ("turntable_motion_40_gateopen.png",  (0.72, 0.90, 0.55), dict(rot_tt=40, gate_open=42)),
        ("machine_gate_closed.png",           (0.15, 0.98, 0.22), dict(), (0.0, 80.0, 100.0)),
    ]
    for item in jobs:
        fname, eye, kw = item[0], item[1], item[2]
        tgt = item[3] if len(item) > 3 else (0.0, 0.0, 105.0)
        render_shaded(load_parts(src_dir, **kw), eye, os.path.join(out_dir, fname), target=tgt)


if __name__ == "__main__":
    main()
