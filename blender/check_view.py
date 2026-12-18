"""자체 점검: 주요 전환 프레임에서 핵심 물체가 카메라 화면 안에 있고, 위 제목 띠·아래 자막에 안 가리고,
다른 물체에 가려지지 않는지 검사한다. 장면 함수가 scene["checks"] = [[프레임, [물체 이름…]], …]를 남겨 둔다.

사용법: python blender/check_view.py -- <장면> <에피소드 id> <총 프레임> [보고서 경로]
판정: 물체 중심(화면 좌표 x 0.06~0.94, y 0.12~0.76) · 렌더에서 숨김 아님 · 카메라→중심 광선이 다른 물체에 먼저 막히지 않음
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

import lib  # noqa: E402
import shots  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
if len(argv) == 1:  # 에피소드 id만 주면 shots.json에서 대사 동기(cues) 장면을 찾아 점검 (Actions prep)
    ep = argv[0]
    sj = json.load(open(os.path.join(lib.ROOT, "episodes", ep, "shots.json")))
    cand = [s_ for s_ in sj["shots"] if "cues" in shots.SHOTS[s_["shot"]].__code__.co_varnames]
    if not cand:
        print("대사 동기 장면 없음 — 점검 생략")
        sys.exit(0)
    name, frames = cand[0]["shot"], cand[0]["frames"]
    report = os.path.join(lib.ROOT, "episodes", ep, "view_check.txt")
else:
    name, ep, frames = argv[0], argv[1], int(argv[2])
    report = argv[3] if len(argv) > 3 else os.path.join(lib.ROOT, "episodes", ep, "view_check.txt")

lib.reset()
lib.setup_render(res_pct=10, samples=1)
cp = os.path.join(lib.ROOT, "episodes", ep, "cues.json")
cues = json.load(open(cp)) if os.path.exists(cp) else None
shots.SHOTS[name](frames=frames, cues=cues)
sc = bpy.context.scene
cam = sc.camera
checks = json.loads(sc.get("checks", "[]"))


def tree(o):
    out = [o]
    for c in o.children:
        out += tree(c)
    return out


def center(o):
    pts = []
    for x in tree(o):
        if x.type in ("MESH", "CURVE"):
            pts += [x.matrix_world @ Vector(c) for c in x.bound_box]
    if not pts:
        return o.matrix_world.translation
    return sum(pts, Vector()) / len(pts)


lines, bad = [], 0
for f, names in checks:
    sc.frame_set(int(f))
    cam = sc.camera  # 컷마다 카메라가 바뀜 (타임라인 마커)
    dg = bpy.context.evaluated_depsgraph_get()
    for n in names:
        o = bpy.data.objects.get(n)
        if o is None:
            lines.append(f"[없음] {f} {n}")
            bad += 1
            continue
        hidden = all(x.hide_render for x in tree(o) if x.type in ("MESH", "CURVE")) or o.hide_render
        curves = [x for x in tree(o) if x.type == "CURVE"]
        if curves:  # 궤적·화살표: 곡선 점들이 화면 안에 80% 이상 (가늘어서 가림 검사는 생략)
            pts = []
            for x in curves:
                for spl in x.data.splines:
                    pts += [x.matrix_world @ Vector(p.co[:3]) for p in spl.points]
            vs = [world_to_camera_view(sc, cam, p) for p in pts]
            frac = sum(1 for v in vs if 0.02 <= v.x <= 0.98 and 0.04 <= v.y <= 0.86 and v.z > 0) / max(1, len(vs))
            ok = (not hidden) and frac >= 0.8
            bad += 0 if ok else 1
            lines.append(f"[{'통과' if ok else '문제'}] 프레임 {f:>5} {n:<14} 곡선 화면 안 {frac:.0%}" + (" 숨김" if hidden else ""))
            continue
        c = center(o)
        v = world_to_camera_view(sc, cam, c)
        # 자막(아래에서 29~42%)·위 제목 띠(82% 위)와 겹치지 않아야 함
        inside = 0.06 <= v.x <= 0.94 and 0.06 <= v.y <= 0.82 and not (0.28 < v.y < 0.44) and v.z > 0
        origin = cam.matrix_world.translation
        d = (c - origin)
        top = o
        while top.parent is not None:  # 같은 사람(뼈대)에 붙은 손·모자 등은 가림으로 치지 않음
            top = top.parent
        own = {x.name for x in tree(top)}
        blocked, hobj, start, left = False, None, origin.copy(), d.length * 0.98
        for _ in range(30):  # 렌더에서 숨겨진 물체·자기 자신은 건너뛰고 계속 광선을 쏨
            hit, loc, _n, _i, hobj, _m = sc.ray_cast(dg, start, d.normalized(), distance=left)
            if not hit:
                break
            if hobj.name in own or hobj.hide_render or hobj.name.startswith(("Fog", "Cloud", "Ghost", "Sea", "Gas")):
                step = (loc - start).length + 0.05
                start, left = loc + d.normalized() * 0.05, left - step
                if left <= 0:
                    break
                continue
            blocked = True
            break
        ok = (not hidden) and inside and not blocked
        bad += 0 if ok else 1
        lines.append(f"[{'통과' if ok else '문제'}] 프레임 {f:>5} {n:<14} 화면좌표 ({v.x:.2f}, {v.y:.2f})"
                     + (" 숨김" if hidden else "") + ("" if inside else " 화면 밖/글자에 가림")
                     + (f" 가려짐({hobj.name})" if blocked else ""))
cue_lines = []
if cues:
    for i, l in enumerate(cues["lines"]):
        cue_lines.append(f"문장 {i:>2}: 프레임 {l['f0']}~{l['f1']}  " + " ".join(f"{w}@{fr}" for w, fr in l["words"]))
txt = "보기 점검 " + ("통과" if bad == 0 else f"문제 {bad}건") + "\n" + "\n".join(lines) + "\n\n대사 프레임(cues):\n" + "\n".join(cue_lines) + "\n"
open(report, "w", encoding="utf-8").write(txt)
print(txt, flush=True)
