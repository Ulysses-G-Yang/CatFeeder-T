# CatFeeder-T promo renders

These images and the short video are **Blender model renders** of the checked v2 assembly STLs in `3d/freecad/asm_stl/`. They are **not photographs of a physical unit**. No physical feeder has been built. Geometry was not changed for these pictures.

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
