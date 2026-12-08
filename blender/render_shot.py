"""장면 하나를 렌더한다.

사용법:
  python blender/render_shot.py -- <장면이름> <출력폴더> [--still N,N,...] [--range A,B] [--res 100] [--samples 48] [--frames 120]
  (pip 패키지 bpy==4.5.* 로 실행 — 블렌더 프로그램 설치 불필요)
  --still 이 있으면 그 프레임만 PNG로, 없으면 전체 프레임을 PNG 연번으로.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402

import lib  # noqa: E402
import shots  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
name, out = argv[0], argv[1]
opts = {}
i = 2
while i < len(argv):
    opts[argv[i].lstrip("-")] = argv[i + 1]
    i += 2

os.makedirs(out, exist_ok=True)
lib.reset()
sc = lib.setup_render(res_pct=int(opts.get("res", 100)), samples=int(opts.get("samples", 48)))
f0, f1 = shots.SHOTS[name](frames=int(opts.get("frames", 120)))
sc.frame_start, sc.frame_end = f0, f1

if "range" in opts:  # 나눠 렌더: --range 1,20
    a, b = [int(x) for x in opts["range"].split(",")]
    sc.frame_start, sc.frame_end = a, b
    sc.render.filepath = os.path.join(out, f"{name}_")
    bpy.ops.render.render(animation=True)
elif "still" in opts:
    for f in [int(x) for x in opts["still"].split(",")]:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out, f"{name}_still_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = os.path.join(out, f"{name}_")
    bpy.ops.render.render(animation=True)
print("DONE", name, flush=True)
