"""장면 하나를 렌더한다.

사용법:
  python blender/render_shot.py -- <장면이름> <출력폴더> [--still N,N,...] [--range A,B] [--res 100] [--samples 48] [--frames 120]
  (pip 패키지 bpy==4.5.* 로 실행 — 블렌더 프로그램 설치 불필요)
  --still 이 있으면 그 프레임만 PNG로, 없으면 전체 프레임을 PNG 연번으로.
"""
import json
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
fn = shots.SHOTS[name]
kw = {}
if "cues" in fn.__code__.co_varnames[:fn.__code__.co_argcount]:
    # 대사 단어의 실제 발화 프레임 (pipeline/plan.py가 만든 episodes/<ep>/cues.json)
    cp = os.path.join(lib.ROOT, "episodes", opts.get("ep", ""), "cues.json")
    kw["cues"] = json.load(open(cp)) if opts.get("ep") and os.path.exists(cp) else None
    print("cues:", "있음" if kw["cues"] else "없음(글자 수로 어림)", flush=True)
f0, f1 = fn(frames=int(opts.get("frames", 120)), **kw)
sc.frame_start, sc.frame_end = f0, f1
if "look" not in opts and opts.get("ep"):  # 대본 script.json의 "look": 2 → 화면 표준 v2
    sp = os.path.join(lib.ROOT, "episodes", opts["ep"], "script.json")
    if os.path.exists(sp):
        lk = json.load(open(sp, encoding="utf-8")).get("look")
        if lk:
            opts["look"] = str(lk)
if opts.get("look") == "2":  # 화면 표준 v2 (blender/look_v2.py)
    import look_v2
    look_v2.apply(sc)

if "range" in opts:  # 나눠 렌더: --range 1,20
    a, b = [int(x) for x in opts["range"].split(",")]
    sc.frame_start, sc.frame_end = a, b
    sc.render.filepath = os.path.join(out, f"{name}_")
    bpy.ops.render.render(animation=True)
elif "still" in opts:
    for f in [int(x) for x in opts["still"].split(",")]:
        sc.frame_set(f)
        if "closeup" in opts:  # 시험용 클로즈업: --closeup 물체이름,거리 (지금 카메라 방향 그대로 피사체 앞으로)
            import mathutils
            on, dist = (opts["closeup"].split(",") + ["1.6"])[:2]
            tgt = bpy.data.objects[on].matrix_world.translation.copy()
            c0 = sc.camera.matrix_world.translation.copy()
            cc = bpy.data.objects.new("CloseCam", bpy.data.cameras.new("CloseCam"))
            sc.collection.objects.link(cc)
            cc.data.lens = 40
            cc.location = tgt + (c0 - tgt).normalized() * float(dist)
            cc.rotation_euler = (tgt - cc.location).to_track_quat("-Z", "Y").to_euler()
            for ch in [o for o in bpy.data.objects if o.parent == sc.camera and o.name.startswith("Look")]:
                ch.parent = cc
            sc.camera = cc
        sc.render.filepath = os.path.join(out, f"{name}_still_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = os.path.join(out, f"{name}_")
    bpy.ops.render.render(animation=True)
print("DONE", name, flush=True)
