# CatFeeder-T promo renders

These images and the short video are **Blender model renders** of the checked v2 assembly STLs in `3d/freecad/asm_stl/`. They are **not photographs of a physical unit**. No physical feeder has been built. Geometry was not changed for these pictures.

## Studio stills (Blender 4.3 Cycles + AgX + OpenImageDenoise)

| File | View |
| --- | --- |
| `01_hero_studio.png` | Front-right 3/4 studio hero shot, gate closed |
| `02_detail_bowl_rfid.png` | Front 3/4 detail shot, gate swung open (~42°), showing the 6-cup liner tray |
| `03_exploded_overview.png` | Single-column vertical exploded overview of all 17 printable parts |

Regenerate with Blender 4.3+ (requires OpenImageDenoise support):

```bash
blender -b --factory-startup -P 3d/render_promo/render_promo_cycles.py -- --final --shot all
```

## Earlier EEVEE stills & mechanism clip

| File | View |
| --- | --- |
| `machine_iso_front_right.png` | Front-right isometric, whole machine, gate closed |
| `machine_front_gate_closed.png` | Front, gate closed |
| `machine_front_gate_open.png` | Front, gate open |
| `machine_exploded.png` | Exploded view of the same parts |
| `machine_top_service.png` | Top service opening |
| `machine_turntable_gate.mp4` | 12 s, 1920×1080: gate opens, turntable rotates, gate closes |

Regenerate with Blender:

```bash
blender -b -P 3d/render_promo/render_promo.py -- stills
blender -b -P 3d/render_promo/render_promo.py -- video
ffmpeg -y -framerate 12 -i 3d/render_promo/_frames/frame_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 3d/render_promo/machine_turntable_gate.mp4
```
