"""5편 데스먼드 도스 — 마에다 절벽(핵소 고지) 한 장면(ep05_ridge). 1단위 = 10m.

설명 원칙 (장면 설계 표준):
- 절벽 높이 120m = 높이 눈금 막대 ②구조 / 일본군 진지·사격선, 부대 후퇴 경로 ②위치·방향
- 부상병 75명 = 누운 캡슐 75개, 한 명씩 밧줄로 내려가 아래에 쌓임 ③원인→결과 + ①수치
- 50·75·100명 막대 세 개 ①수치 비교
- 도스는 늘 카메라를 보고 서 있음(앞모습). 모든 등장은 대사 낱말 프레임(cues)
"""
import json
import math
import os
import random

import bpy
from mathutils import Vector

import lib
import lib_map as M
from shots_ep03 import Cues, _cam_station

H = 12.0          # 절벽 높이 120m
OVER = 0.9        # 꼭대기 3.5m가 앞으로 튀어나온 처마
ROPE = Vector((0.0, -OVER - 0.25, 0.0))   # 밧줄이 내려가는 자리 (처마 바깥)
DOSS = Vector((0.9, -OVER + 0.35, H))     # 도스가 서는 자리 (가장자리)


def box(name, x0, x1, y0, y1, z0, z1, m_):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.name = name
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    o.data.materials.append(m_)
    return o


def rock_mat():
    m = bpy.data.materials.new("Rock")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.95
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.6
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])  # 늘어난 상자에서도 바위 결이 고르게
    n.inputs["Detail"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.09, 0.075, 0.06, 1)
    ramp.color_ramp.elements[1].color = (0.42, 0.35, 0.25, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.4
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m


def cliff():
    rm = rock_mat()
    grass = lib.mat("TopSoil", (0.2, 0.17, 0.1), rough=0.95)
    box("Plateau", -14, 14, 0, 16, 0, H, rm)
    box("Overhang", -14, 14, -OVER, 0.01, H - 3.5, H, rm)
    box("TopLayer", -14, 14, -OVER, 16, H - 0.02, H + 0.05, grass)
    box("Base", -30, 30, -30, 0.5, -0.4, 0.0, lib.mat("BaseGround", (0.18, 0.16, 0.12), rough=0.95))
    # 화물 그물 (부대가 오르내린 길) — 처마 왼쪽
    net_m = lib.mat("Net", (0.35, 0.3, 0.2), rough=0.9)
    net = box("CargoNet", -7.2, -5.8, -OVER - 0.05, -OVER - 0.02, 0.0, H, net_m)
    return net


def person(name, color, loc, lying=False, scale=1.0, cross=False):
    """사람 기호: 몸(캡슐)+머리. lying이면 누운 부상병. 키 약 1.8m=0.18 → 보이게 2배"""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    m_ = lib.mat(name + "M", color, rough=0.7)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.09, depth=0.26, location=(0, 0, 0.15))
    b = bpy.context.object
    b.data.materials.append(m_)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.075, location=(0, 0, 0.35))
    hd = bpy.context.object
    hd.data.materials.append(lib.mat(name + "Skin", (0.75, 0.55, 0.42), rough=0.6))
    parts = [b, hd]
    if cross:  # 의무병 완장: 흰 바탕 붉은 십자 (앞쪽 = -Y)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.092, 0.2))
        w = bpy.context.object
        w.scale = (0.09, 0.01, 0.09)
        w.data.materials.append(M.emit_mat(name + "White", (1, 1, 1), 1.5))
        parts.append(w)
        for sx, sz in ((0.06, 0.018), (0.018, 0.06)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.099, 0.2))
            c = bpy.context.object
            c.scale = (sx, 0.01, sz)
            c.data.materials.append(M.emit_mat(name + "Red", (1, 0.05, 0.05), 3.0))
            parts.append(c)
    for p in parts:
        p.parent = root
    root.location = loc
    if lying:
        root.rotation_euler = (math.radians(90), 0, math.radians(90))
        root.location = loc + Vector((0, 0, 0.09 * scale))
    root.scale = (scale,) * 3
    return root, m_


def ep05_ridge(frames=1500, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep05-doss", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(5)
    lib.world((0.05, 0.06, 0.09), 0.6)
    net = cliff()

    # ---- 조명: 황혼(차가움) → 포격(붉은 섬광) → 구조(차가운 달빛) → 훈장·여운(따뜻함) ----
    key = lib.sun(rot=(math.radians(55), 0, math.radians(-30)), energy=4.5, color=(0.75, 0.82, 1.0), angle=4)
    for f, (e, col) in [(1, (4.5, (0.75, 0.82, 1.0))), (C.start(12), (4.5, (0.75, 0.82, 1.0))),
                        (C.start(12) + 20, (5.5, (1.0, 0.82, 0.55))), (frames, (5.5, (1.0, 0.82, 0.55)))]:
        key.data.energy = e
        key.data.color = col
        key.data.keyframe_insert("energy", frame=f)
        key.data.keyframe_insert("color", frame=f)

    # ---- 도스 (앞모습, 의무병 완장) ----
    S = 2.2  # 기호 크기 배율
    doss, doss_m = person("Doss", (0.36, 0.38, 0.22), DOSS, scale=S, cross=True)
    glow_m = M.emit_mat("DossGlow", (1.0, 0.8, 0.3), 0.0)
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=0.5, fill_type="NGON", location=DOSS + Vector((0, 0, 0.02)))
    halo = bpy.context.object
    halo.name = "DossHalo"
    halo.data.materials.append(glow_m)
    hs = glow_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f, v in [(C.word(1, "데스먼드") - 1, 0.0), (C.word(1, "데스먼드") + 6, 4.0),
                 (C.start(6), 1.0), (C.word(6, "혼자"), 6.0), (C.end(6), 2.0)]:
        hs.default_value = v
        hs.keyframe_insert("default_value", frame=f)

    # ---- ① 총 0정: 도스 옆 소총 기호 + 붉은 X ----
    gun_m = lib.mat("Rifle", (0.3, 0.28, 0.25), rough=0.6)
    gun = box("Rifle", -0.55, 0.55, -0.03, 0.03, -0.03, 0.03, gun_m)
    gun.location = DOSS + Vector((-0.85, -0.2, 0.75))
    gun.rotation_euler = (0, math.radians(-35), 0)
    x_m = M.emit_mat("NoGun", (1.0, 0.1, 0.08), 6.0)
    xs = []
    for a in (45, -45):
        b = box(f"NoGunX{a}", -0.45, 0.45, -0.035, 0.035, -0.035, 0.035, x_m)
        b.location = gun.location + Vector((0, -0.08, 0))
        b.rotation_euler = (0, math.radians(a), 0)
        bpy.context.view_layer.update()
        b.parent = gun
        b.matrix_parent_inverse = gun.matrix_world.inverted()
        xs.append(b)
    fg = C.word(0, "총을")
    M.hide_until(gun, fg)
    for b in xs:
        b.hide_render = True
        b.keyframe_insert("hide_render", frame=fg + 7)
        b.hide_render = False
        b.keyframe_insert("hide_render", frame=fg + 8)
    M.hide_from(gun, C.start(3))

    # ---- 동료들 (파랑) — 겁쟁이 소리: 도스에게서 떨어져 섬 → 후퇴: 그물을 타고 아래로 ----
    mates = []
    for i in range(12):
        p0 = Vector((rnd.uniform(-5.5, -1.5), rnd.uniform(0.6, 3.5), H))
        m, _ = person(f"Mate{i}", (0.18, 0.32, 0.62), p0, scale=S)
        mates.append((m, p0))
    fco = C.word(2, "겁쟁이")
    fre = C.word(4, "부대")
    for i, (m, p0) in enumerate(mates):
        m.keyframe_insert("location", frame=fco)
        far = p0 + Vector((-1.2, 0.6, 0))
        m.location = far
        m.keyframe_insert("location", frame=fco + 12)
        m.keyframe_insert("location", frame=fre + i)
        m.location = Vector((-6.5, -OVER - 0.25, H))
        m.keyframe_insert("location", frame=fre + 12 + i)
        m.location = Vector((-6.5 + rnd.uniform(-0.3, 0.3), -OVER - 0.25, 0.0))
        m.keyframe_insert("location", frame=fre + 34 + i)
        m.location = Vector((-6.5 + rnd.uniform(-3, 0), rnd.uniform(-6, -3), 0.0))
        m.keyframe_insert("location", frame=fre + 46 + i)
    # 후퇴 경로 화살표 (위 → 그물 → 아래)
    blue = M.emit_mat("Retreat", (0.35, 0.65, 1.0), 4.0)
    ret = M.arc(Vector((-3.5, 2.0, H + 0.2)), Vector((-6.5, -OVER - 0.3, H + 0.2)), 0.6, "RetreatTop", blue, width=0.06)
    M.draw_on(ret, fre - 4, fre + 10)
    ret2 = M.arc(Vector((-6.5, -OVER - 0.4, H)), Vector((-6.5, -OVER - 0.4, 0.3)), 0.0, "RetreatDown", blue, width=0.06)
    M.draw_on(ret2, fre + 8, fre + 30)
    for o in (ret, ret2):
        M.hide_from(o, C.start(6))

    # ---- ② 높이 120m 눈금 ----
    meas_m = M.emit_mat("Measure", (1.0, 0.85, 0.3), 5.0)
    bar = M.arc(Vector((4.5, -OVER - 0.6, 0.05)), Vector((4.5, -OVER - 0.6, H)), 0.0, "HeightBar", meas_m, width=0.05)
    fh = C.word(3, "백이십")
    M.draw_on(bar, fh - 6, fh + 16)
    ticks = []
    for k in range(5):
        z = H * k / 4
        t = box(f"Tick{k}", 4.2, 4.8, -OVER - 0.63, -OVER - 0.57, z - 0.03, z + 0.03, meas_m)
        M.hide_until(t, fh - 6 + k * 4)
        ticks.append(t)
    for o in [bar] + ticks:
        M.hide_from(o, C.start(5))

    # ---- ② 일본군 진지와 사격 (먼 쪽 꼭대기) ----
    jm = M.emit_mat("JapPos", (0.9, 0.12, 0.08), 1.5)
    fire_m = M.emit_mat("JapFire", (1.0, 0.3, 0.1), 6.0)
    f_att = C.word(4, "반격")
    fires = []
    for i in range(5):
        x = -4 + 2.2 * i
        b = box(f"JapNest{i}", x - 0.35, x + 0.35, 10.5, 11.2, H, H + 0.4, jm)
        M.pop_in(b, f_att - 8 + i * 2)
        a = M.arc(Vector((x, 10.5, H + 0.3)), Vector((x * 0.6 - 1.5, 2.5, H + 0.1)), 0.5, f"JapFire{i}", fire_m, width=0.035)
        M.draw_on(a, f_att + i * 3, f_att + 12 + i * 3)
        M.hide_from(a, C.start(6))
        fires.append(a)
    lib.flashes([Vector((-2, 2.5, H + 0.6))] * 3, [f_att + 12, f_att + 18, f_att + 26], energy=4000,
                color=(1.0, 0.45, 0.2), dur=4)

    # ---- ① 부상병 75명 (누운 기호) ----
    wounded = []
    for i in range(75):
        p = Vector((rnd.uniform(-5.0, 5.5), rnd.uniform(0.5, 6.0), H + 0.05))
        w, wm = person(f"Wounded{i}", (0.5, 0.42, 0.3), p, lying=True, scale=S * 0.9)
        wounded.append((w, p, wm))
    fwd = C.word(5, "부상병")
    for i, (w, p, wm) in enumerate(wounded):
        M.hide_until(w, fwd - 4 + (i % 15))

    # ---- ③ 그루터기 + 밧줄 + 매듭 ----
    stump_m = lib.mat("Stump", (0.3, 0.2, 0.12), rough=0.8)
    bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.28, depth=0.5, location=(0.0, 0.9, H + 0.25))
    stump = bpy.context.object
    stump.name = "Stump"
    stump.data.materials.append(stump_m)
    rope_m = M.emit_mat("Rope", (0.95, 0.85, 0.6), 2.5)
    rope_top = M.arc(Vector((0.0, 0.9, H + 0.35)), Vector((ROPE.x, ROPE.y, H + 0.25)), 0.1, "RopeTop", rope_m, width=0.03)
    rope = M.arc(Vector((ROPE.x, ROPE.y, H + 0.25)), Vector((ROPE.x, ROPE.y, 0.1)), 0.0, "Rope", rope_m, width=0.03)
    knot_m = M.emit_mat("Knot", (1.0, 0.85, 0.3), 0.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.18, minor_radius=0.05, location=(ROPE.x, ROPE.y, H + 0.3))
    knot = bpy.context.object
    knot.name = "Knot"
    knot.data.materials.append(knot_m)
    fst = C.word(7, "그루터기")
    M.pop_in(stump, fst - 2)
    M.draw_on(rope_top, C.word(7, "밧줄"), C.word(7, "밧줄") + 10)
    M.draw_on(rope, C.word(7, "밧줄") + 6, C.word(7, "밧줄") + 26)
    M.pop_in(knot, C.word(7, "매듭"))
    ks = knot_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f, v in [(C.word(7, "매듭") - 1, 0.0), (C.word(7, "매듭") + 4, 10.0), (C.word(7, "매듭") + 30, 2.0)]:
        ks.default_value = v
        ks.keyframe_insert("default_value", frame=f)

    # ---- ③ 한 명씩 내려감: 1번(8문장) · 2번(9문장) · 나머지 73명(10문장 동안 점점 빠르게) ----
    gold_m = M.emit_mat("Saved", (1.0, 0.8, 0.3), 3.0)
    f8 = C.word(8, "한")
    times = [(f8, 46), (C.start(9) + 4, 40)]
    t0, t1 = C.start(9) + 14, C.end(10) - 14  # 9~10문장 동안 점점 빠르게 (카메라가 떠나기 전에 끝)
    for k in range(73):
        fk = t0 + int((t1 - t0 - 14) * (k / 72) ** 0.8)
        times.append((fk, 14))
    rows = 9
    for i, ((w, p, wm), (fs, dur)) in enumerate(zip(wounded, times)):
        slot = Vector((-2.2 + 0.55 * (i % rows) + 0.0, -3.0 - 0.55 * (i // rows), 0.02))
        edge = Vector((ROPE.x, ROPE.y + 0.4, H + 0.1))
        down = Vector((ROPE.x, ROPE.y, 0.3))
        w.keyframe_insert("location", frame=fs)
        w.location = edge
        w.keyframe_insert("location", frame=fs + int(dur * 0.25))
        w.location = Vector((ROPE.x, ROPE.y, H - 0.2))
        w.keyframe_insert("location", frame=fs + int(dur * 0.35))
        w.location = down
        w.keyframe_insert("location", frame=fs + int(dur * 0.85))
        w.location = slot + Vector((0, 0, 0.09 * S * 0.9))
        w.keyframe_insert("location", frame=fs + dur)
        # 내려온 사람은 금색 (구해진 사람)
        pb = wm.node_tree.nodes["Principled BSDF"]
        for key_ in ("Base Color", "Emission Color"):
            pb.inputs[key_].keyframe_insert("default_value", frame=fs + dur)
            pb.inputs[key_].default_value = (1.0, 0.8, 0.3, 1)
            pb.inputs[key_].keyframe_insert("default_value", frame=fs + dur + 2)
        e = pb.inputs["Emission Strength"]
        e.keyframe_insert("default_value", frame=fs + dur)
        e.default_value = 2.5
        e.keyframe_insert("default_value", frame=fs + dur + 2)

    # ---- ① 50 · 75 · 100 비교 막대 (아래 왼쪽) ----
    grey_m = M.emit_mat("BarGrey", (0.3, 0.33, 0.4), 0.15)
    bar_gold = M.emit_mat("BarGold", (0.9, 0.6, 0.1), 0.5)
    bars = []
    for k, (n, key_, m_) in enumerate([(50, "오십", grey_m), (75, "칠십오", bar_gold), (100, "백", grey_m)]):
        x = -7.5 + 1.3 * k
        hgt = n * 0.07
        b = box(f"Bar{n}", x - 0.45, x + 0.45, -4.5, -3.6, 0.0, hgt, m_)
        b.location.z = 0.0
        b.scale.z = 0.001
        bpy.context.view_layer.update()
        fb = C.word(11, key_)
        b.keyframe_insert("scale", frame=fb)
        b.scale.z = hgt
        b.keyframe_insert("scale", frame=fb + 10)
        b.location.z = 0.0
        bars.append(b)
    # 막대는 바닥에서 위로 자라게 원점을 바닥으로
    for b in bars:
        b.location.z = 0
        b.data.transform(__import__("mathutils").Matrix.Translation((0, 0, 0.5)))

    # ---- 훈장 (도스 머리 위, 10월) ----
    medal_m = M.emit_mat("Medal", (1.0, 0.78, 0.25), 6.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=0.45, depth=0.08, location=DOSS + Vector((0, 0, 1.6)),
                                        rotation=(math.radians(90), 0, 0))
    medal = bpy.context.object
    medal.name = "Medal"
    medal.data.materials.append(medal_m)
    M.pop_in(medal, C.word(12, "명예훈장"))

    # ---- 카메라: 절벽 앞 왼쪽(한 방향)에서 이어서 이동 ----
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=30)
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.collection.objects.link(aim)
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"

    def look(t, d, pitch, yaw=-28, k=0.12):
        pr, yr = math.radians(pitch), math.radians(yaw)
        h = d * math.cos(pr)
        cam_p = t + Vector((-h * math.sin(yr), -h * math.cos(yr), d * math.sin(pr)))
        return (cam_p, t - Vector((0, 0, d * k)))

    T = 15
    head = DOSS + Vector((0, 0, 0.5))
    top_mid = Vector((0.0, 2.5, H))
    st = [
        (1, *look(head, 5.5, 14, k=0.05), 32),                         # 0 도스 + 총 X
        (C.start(1) + 3, *look(head, 3.5, 8, k=0.03), 34),             # 1 의무병
        (C.start(2) + 3, *look(top_mid + Vector((-1, 0, 0.4)), 11, 30, k=0.22), 30),  # 2 떨어진 동료들
        (C.start(3) + 3, *look(Vector((0, 0, H * 0.55)), 30, 10), 30),  # 3 절벽 높이
        (C.start(4) + 3, *look(Vector((-1, 3, H * 0.75)), 32, 26), 30),  # 4 반격·후퇴
        (C.start(5) + 3, *look(top_mid + Vector((0, 0.5, 0)), 13, 46), 30),  # 5 부상병
        (C.start(6) + 3, *look(head, 4.0, 12, k=0.03), 34),            # 6 혼자
        (C.start(7) + 3, *look(Vector((0.0, 0.0, H + 0.3)), 5.5, 28), 32),  # 7 그루터기·밧줄
        (C.start(8) + 3, *look(Vector((0.0, -1.0, H * 0.45)), 17, 8), 30),  # 8 한 명씩
        (C.start(9) + 3, *look(Vector((0.0, -1.0, H * 0.45)), 17, 10), 30),
        (C.start(10) + 3, *look(Vector((-0.5, -1.5, H * 0.4)), 29, 8, k=0.2), 30),  # 10 75명
        (C.start(11) + 3, *look(Vector((-5.0, -4.0, 2.5)), 13, 16), 30),  # 11 50·75·100
        (C.start(12) + 3, *look(head + Vector((0, 0, 0.6)), 6.0, 12, k=0.04), 32),  # 12 훈장
        (C.start(13) + 3, *look(Vector((-1.0, -2.0, H * 0.42)), 40, 14, k=0.15), 30),  # 13 결말
        (frames, *look(Vector((-1.0, -2.0, H * 0.42)), 43, 15, k=0.15), 30),
    ]
    prev = None
    for k, (f, loc, tgt, lens) in enumerate(st):
        if prev is not None:
            hold_f = max(prev[0] + 1, f - T)
            if 1 <= k <= 14:
                hold_f = max(prev[0] + 1, min(hold_f, C.end(k - 1)), f - 2 * T)
            _cam_station(cam, aim, hold_f, prev[1], prev[2], lens=prev[3])
        _cam_station(cam, aim, f, loc, tgt, lens=lens)
        prev = (f, loc, tgt, lens)

    bpy.context.scene["checks"] = json.dumps([
        [fg + 10, ["Doss", "Rifle"]], [C.word(1, "데스먼드") + 6, ["Doss"]], [fco + 12, ["Doss", "Mate0"]],
        [fh + 16, ["HeightBar"]], [fre + 30, ["RetreatDown"]], [fwd + 12, ["Wounded5"]],
        [C.word(6, "혼자") + 4, ["Doss"]], [C.word(7, "매듭") + 4, ["Knot", "Stump"]],
        [f8 + 30, ["Wounded0", "Rope"]], [C.end(10) - 14, ["Wounded74", "Rope"]],
        [C.word(11, "칠십오") + 10, ["Bar50", "Bar75", "Bar100"]], [C.word(12, "명예훈장") + 8, ["Medal", "Doss"]],
        [C.end(13), ["Doss", "Wounded40"]]])
    return 1, frames


SHOTS5 = {"ep05_ridge": ep05_ridge}
