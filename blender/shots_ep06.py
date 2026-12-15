"""6편 1914 크리스마스 휴전 — 참호 두 줄과 무인지대 한 장면(ep06_truce). 1단위 = 1m.

설명 원칙 (장면 설계 표준):
- 참호 사이 거리 = 금색 눈금(②위치) / 독일군 트리·노래가 건너가는 빛줄기(③원인→결과: 노래 → 답가 → 휴전)
- 빈손으로 나온 병사·악수·선물·묘비·공(사건 하나씩) / 긴 전선과 수많은 병사(①규모 10만) / 다시 겨눈 총구 붉은 조준선(③결말)
- 사람은 뼈대·얼굴·군복·모자가 있는 모델(lib_human), 물건은 실제 모양(트리·촛불·공·담배갑·초콜릿·나무 십자가·모래주머니·철조망)
- 얼굴이 보이게: 걷는 사람은 카메라 쪽으로, 악수는 옆에서
"""
import json
import math
import os
import random

import bpy
from mathutils import Vector

import lib
import lib_human as Hm
import lib_map as M
from shots_ep03 import Cues, _cam_station

YG, YB = 14.0, -14.0      # 독일군·영국군 참호 중심
STEP = -0.9               # 사격 발판 높이 (머리·어깨가 모래주머니 위로)
FLOOR = -1.4


def box(name, x0, x1, y0, y1, z0, z1, m_):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.name = name
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    o.data.materials.append(m_)
    return o


def frost_mat():
    m = bpy.data.materials.new("Frost")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.35
    n.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.16, 0.13, 0.1, 1)       # 진흙
    ramp.color_ramp.elements[1].color = (0.62, 0.62, 0.6, 1)       # 서리
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[1].position = 0.62
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.5
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def ground(L=90):
    fm = frost_mat()
    mud = lib.mat("TrenchMud", (0.12, 0.09, 0.07), rough=0.95)
    for (y0, y1) in [(-60, YB - 0.8), (YB + 0.8, YG - 0.8), (YG + 0.8, 60)]:
        box("Ground", -L, L, y0, y1, -2.0, 0.0, fm)
    for y in (YG, YB):
        box("TrenchFloor", -L, L, y - 0.8, y + 0.8, -2.0, FLOOR, mud)
    # 사격 발판 (적을 향한 쪽 벽에 붙은 단)
    box("StepG", -L, L, YG - 0.8, YG - 0.25, FLOOR, STEP, mud)
    box("StepB", -L, L, YB + 0.25, YB + 0.8, FLOOR, STEP, mud)


def parapet(name, y, L=90):
    """모래주머니 담 (배열 모디파이어로 긴 전선까지)"""
    sb = lib.mat(name + "Bag", (0.36, 0.32, 0.23), rough=0.95)
    objs = []
    for r in range(2):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=1,
                                             location=(-L + (0.26 if r else 0), y, 0.12 + r * 0.21))
        b = bpy.context.object
        b.name = f"{name}{r}"
        b.scale = (0.27, 0.18, 0.12)
        b.data.materials.append(sb)
        bpy.ops.object.shade_smooth()
        a = b.modifiers.new("arr", "ARRAY")
        a.count = int(2 * L / 0.52)
        a.relative_offset_displace = (0.96, 0, 0)
        objs.append(b)
    return objs


def wire_line(name, y, L=40, step=3.0):
    wood = lib.mat("Stake", (0.1, 0.07, 0.05), rough=0.9)
    wm = lib.mat("Wire", (0.1, 0.1, 0.1), rough=0.5, metal=0.8)
    x = -L
    tops = []
    while x <= L:
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.04, depth=1.1, location=(x, y, 0.45))
        bpy.context.object.data.materials.append(wood)
        tops.append(Vector((x, y, 0.85)))
        x += step
    for dz in (0.0, -0.35):
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.007
        sp = cu.splines.new("POLY")
        sp.points.add(len(tops) - 1)
        for i, t in enumerate(tops):
            sp.points[i].co = (t.x, t.y, t.z + dz - 0.06 * (i % 2), 1)
        o = bpy.data.objects.new(name, cu)
        bpy.context.collection.objects.link(o)
        cu.materials.append(wm)


def xmas_tree(name, loc, h=0.9):
    """작은 전나무 + 촛불 6개 (빛나는 점 + 작은 조명)"""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc
    green = lib.mat("Fir", (0.04, 0.16, 0.06), rough=0.8)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.03, depth=0.2, location=(0, 0, 0.1))
    trunk = bpy.context.object
    trunk.data.materials.append(lib.mat("Bark", (0.2, 0.12, 0.06)))
    parts = [trunk]
    for k, (r, z) in enumerate([(0.32, 0.3), (0.25, 0.52), (0.16, 0.72)]):
        bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=r * h / 0.9, depth=0.36 * h / 0.9, location=(0, 0, z * h / 0.9))
        c = bpy.context.object
        c.data.materials.append(green)
        parts.append(c)
    flame = M.emit_mat("Candle", (1.0, 0.72, 0.3), 12.0)
    rnd = random.Random(hash(name) % 100)
    for k in range(6):
        a = k * 1.05
        z = 0.28 + 0.07 * k
        r = 0.26 - 0.03 * k
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(r * math.cos(a), r * math.sin(a), z * h / 0.9 + 0.03))
        c = bpy.context.object
        c.data.materials.append(flame)
        parts.append(c)
    L = bpy.data.lights.new(name + "Glow", "POINT")
    L.energy = 18
    L.color = (1.0, 0.65, 0.3)
    L.shadow_soft_size = 0.3
    lo = bpy.data.objects.new(name + "Glow", L)
    bpy.context.collection.objects.link(lo)
    lo.location = (0, -0.25, 0.5)
    parts.append(lo)
    for p in parts:
        p.parent = root
    return root, L


def football(loc):
    m = bpy.data.materials.new("Leather")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.45
    v = nt.nodes.new("ShaderNodeTexVoronoi")  # 가죽 조각 이음새
    v.feature = "DISTANCE_TO_EDGE"
    v.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.12, 0.06, 0.02, 1)
    ramp.color_ramp.elements[1].color = (0.45, 0.24, 0.1, 1)
    ramp.color_ramp.elements[1].position = 0.06
    nt.links.new(v.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, location=loc)
    b = bpy.context.object
    b.name = "Ball"
    b.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return b


def gift(name, kind, loc):
    """담배 통(납작한 금속 통) · 초콜릿(포장된 판)"""
    if kind == "tin":
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        o = bpy.context.object
        o.scale = (0.13, 0.09, 0.03)
        o.data.materials.append(lib.mat(name + "M", (0.72, 0.6, 0.25), rough=0.3, metal=0.9))
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        o = bpy.context.object
        o.scale = (0.16, 0.07, 0.015)
        o.data.materials.append(lib.mat(name + "M", (0.6, 0.08, 0.08), rough=0.5))
    o.name = name
    return o


def cross(name, loc):
    wood = lib.mat("CrossWood", (0.36, 0.25, 0.14), rough=0.8)
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.45))
    v = bpy.context.object
    v.scale = (0.06, 0.04, 0.9)
    parts.append(v)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.68))
    h = bpy.context.object
    h.scale = (0.42, 0.04, 0.06)
    parts.append(h)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0.6, 0.0))
    mound = bpy.context.object
    mound.scale = (0.45, 0.9, 0.18)
    mound.data.materials.append(lib.mat("Mound", (0.18, 0.13, 0.09), rough=0.95))
    for p in parts:
        p.data.materials.append(wood)
    for p in parts + [mound]:
        p.parent = root
    root.location = loc
    return root


def crowd_proto():
    """먼 거리용 단순 사람 (긴 전선의 수많은 병사) — 몸·머리·모자"""
    objs = []
    for k, col in enumerate([(0.42, 0.37, 0.22), (0.33, 0.36, 0.33)]):
        parts = []
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.17, depth=1.0, location=(0, 0, 0.9))
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.08, depth=0.5, location=(0.09, 0, 0.25))
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.08, depth=0.5, location=(-0.09, 0, 0.25))
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.11, location=(0, 0, 1.55))
        parts.append(bpy.context.object)
        for p in parts:
            p.data.materials.append(lib.mat(f"Crowd{k}", col, rough=0.85))
        bpy.ops.object.select_all(action="DESELECT")
        for p in parts:
            p.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        o = bpy.context.object
        o.name = f"CrowdProto{k}"
        o.location = (0, 0, -50)
        objs.append(o)
    return objs


def ep06_truce(frames=1500, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep06-truce", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(6)
    lib.world((0.04, 0.06, 0.12), 1.0)
    ground()
    parapet("ParaG", YG - 0.95)
    parapet("ParaB", YB + 0.95)
    wire_line("WireG", YG - 4.0)
    wire_line("WireB", YB + 4.0)
    # 포탄 구덩이 (무인지대)
    for i in range(14):
        x, y = rnd.uniform(-14, 14), rnd.uniform(-9, 9)
        if abs(x) < 3 and abs(y) < 3:
            continue
        bpy.ops.mesh.primitive_torus_add(major_radius=rnd.uniform(0.6, 1.2), minor_radius=0.18, location=(x, y, 0.02))
        t = bpy.context.object
        t.scale.z = 0.4
        t.data.materials.append(lib.mat("Crater", (0.14, 0.11, 0.08), rough=0.95))

    # ---- 조명: 밤(달빛 + 촛불) → 아침(서리 낀 흐린 빛) → 다시 전쟁(차가운 회색) → 밤 ----
    moon = lib.sun(rot=(math.radians(55), 0, math.radians(150)), energy=0.6, color=(0.55, 0.65, 1.0), angle=2)
    day = lib.sun(rot=(math.radians(60), 0, math.radians(-40)), energy=0.0, color=(1.0, 0.92, 0.82), angle=6)
    f_morning = C.start(5)
    f_war = C.start(12)
    f_night = C.start(13)
    wbg = bpy.context.scene.world.node_tree.nodes["Background"]
    for f, (me, de, wc) in [(1, (1.6, 0.0, (0.04, 0.06, 0.12))), (f_morning - 8, (1.6, 0.0, (0.04, 0.06, 0.12))),
                            (f_morning + 12, (0.1, 3.2, (0.45, 0.5, 0.58))), (f_war - 6, (0.1, 3.2, (0.45, 0.5, 0.58))),
                            (f_war + 10, (0.1, 1.4, (0.2, 0.22, 0.26))), (f_night - 6, (0.1, 1.4, (0.2, 0.22, 0.26))),
                            (f_night + 14, (1.6, 0.0, (0.04, 0.06, 0.12)))]:
        moon.data.energy = me
        day.data.energy = de
        moon.data.keyframe_insert("energy", frame=f)
        day.data.keyframe_insert("energy", frame=f)
        wbg.inputs["Color"].default_value = (*wc, 1)
        wbg.inputs["Color"].keyframe_insert("default_value", frame=f)

    # ---- 병사들 (참호 사격 발판 위) ----
    G, B = [], []
    for i, x in enumerate([-6, -3.6, -1.2, 1.2, 3.6, 6]):
        g = Hm.human(f"Ger{i}", "de", loc=(x + 0.3, YG - 0.5, STEP), rot_z=0.0, rifle=True,
                     skin=(0.8 - 0.04 * (i % 3), 0.6, 0.47))
        b = Hm.human(f"Brit{i}", "uk", loc=(x - 0.3, YB + 0.5, STEP), rot_z=math.pi, rifle=True,
                     skin=(0.76 + 0.03 * (i % 3), 0.57, 0.44))
        Hm.pose(g, "stand", 1)
        Hm.pose(b, "stand", 1)
        G.append(g)
        B.append(b)

    # ---- ② 참호 사이 거리 (금색 눈금) ----
    gold = M.emit_mat("Measure", (1.0, 0.82, 0.3), 6.0)
    meas = M.arc(Vector((-8.5, YB + 1.0, 0.6)), Vector((-8.5, YG - 1.0, 0.6)), 0.0, "Measure", gold, width=0.07)
    fm = C.word(1, "수십")
    M.draw_on(meas, fm - 8, fm + 12)
    ticks = []
    for k in range(7):
        y = YB + 1.0 + (YG - YB - 2.0) * k / 6
        t = box(f"Tick{k}", -9.0, -8.0, y - 0.05, y + 0.05, 0.55, 0.65, gold)
        M.hide_until(t, fm - 8 + 3 * k)
        ticks.append(t)
    for o in [meas] + ticks:
        M.hide_from(o, C.start(2))

    # ---- ③ 트리 → 노래 → 답가 ----
    trees = []
    ft = C.word(2, "트리")
    for k, x in enumerate([-5.0, -2.4, 0.2, 2.8, 5.4]):
        tr_, light = xmas_tree(f"Tree{k}", Vector((x, YG - 0.95, 0.36)))
        tr_.scale = (0.001,) * 3
        tr_.keyframe_insert("scale", frame=ft - 6 + 3 * k)
        tr_.scale = (1, 1, 1)
        tr_.keyframe_insert("scale", frame=ft + 6 + 3 * k)
        trees.append(tr_)
        M.hide_from(tr_, f_war)
    song_m = M.emit_mat("Song", (1.0, 0.85, 0.45), 6.0)
    fs = C.word(3, "노래")
    songs = []
    for k in range(4):
        a0 = Vector((-4.5 + 3 * k, YG - 1.2, 1.4))
        a1 = Vector((-4.0 + 2.8 * k, YB + 1.2, 1.4))
        s = M.arc(a0, a1, 2.2, f"SongG{k}", song_m, width=0.035)
        M.draw_on(s, fs + 3 * k, fs + 34 + 3 * k)
        M.hide_from(s, C.start(5))
        songs.append(s)
    fr_ = C.word(4, "노래")
    reply_m = M.emit_mat("Reply", (0.6, 0.85, 1.0), 6.0)
    for k in range(4):
        a0 = Vector((-4.0 + 2.8 * k, YB + 1.2, 1.4))
        a1 = Vector((-4.5 + 3 * k, YG - 1.2, 1.4))
        s = M.arc(a0, a1, 1.6, f"SongB{k}", reply_m, width=0.035)
        M.draw_on(s, fr_ - 6 + 2 * k, fr_ + 10 + 2 * k)  # 짧은 문장 안에 다 그려지게
        M.hide_from(s, C.start(5))
        songs.append(s)
    for g in G:
        Hm.pose(g, "stand", fs - 6)
        Hm.pose(g, "sing", fs)
        Hm.pose(g, "sing", C.end(4))
        Hm.pose(g, "stand", C.end(4) + 8)
    for b in B:
        Hm.pose(b, "stand", fr_ - 8)
        Hm.pose(b, "sing", fr_ - 2)
        Hm.pose(b, "sing", C.end(4))
        Hm.pose(b, "stand", C.end(4) + 8)

    # ---- 빈손으로 나온 영국 병사(토미) → 독일 병사(프리츠)와 악수 ----
    tommy, fritz = B[2], G[3]
    # 빈손: 토미의 소총은 참호에 두고 나옴
    for n in Hm.rifle_parts(tommy):
        M.hide_from(bpy.data.objects[n], f_morning)
    for n in Hm.rifle_parts(fritz):
        M.hide_from(bpy.data.objects[n], C.start(6))
    fo = C.word(5, "나섭")
    t_start = Vector(tommy.location)
    tommy.keyframe_insert("location", frame=fo - 14)
    tommy.location = Vector((t_start.x, YB + 1.3, 0.0))
    tommy.keyframe_insert("location", frame=fo)
    Hm.walk(tommy, (t_start.x, YB + 1.3, 0.0), (0.0, -0.42, 0.0), fo, C.word(7, "악수") - 6, step=9)
    f_start = Vector(fritz.location)
    f_go = C.start(6) + 4
    fritz.keyframe_insert("location", frame=f_go - 12)
    fritz.location = Vector((f_start.x, YG - 1.3, 0.0))
    fritz.keyframe_insert("location", frame=f_go)
    Hm.walk(fritz, (f_start.x, YG - 1.3, 0.0), (0.0, 0.42, 0.0), f_go, C.word(7, "악수") - 6, step=9)
    fh = C.word(7, "악수")
    for p_ in (tommy, fritz):
        Hm.pose(p_, "stand", fh - 4)
        Hm.pose(p_, "hand_out", fh + 2)
        Hm.pose(p_, "hand_out", fh + 16)
        Hm.pose(p_, "hand_out", fh + 18, {"forearm.R": (-25, 0, 0)})
        Hm.pose(p_, "hand_out", fh + 22)
        Hm.pose(p_, "stand", C.end(7) + 4)

    # ---- 선물·묘비 (다른 병사들도 나옴) ----
    others = [(B[0], (-2.2, -1.2)), (B[1], (-2.6, 5.3)), (B[3], (1.6, -1.6)), (G[1], (-2.0, 0.2)), (G[2], (-4.0, 4.6)),
              (G[4], (3.4, 2.8))]
    fo8 = C.start(8) - 26
    for k, (p_, dst) in enumerate(others):
        side = 1 if p_.name.startswith("Ger") else -1
        s0 = Vector(p_.location)
        for n in Hm.rifle_parts(p_):
            M.hide_from(bpy.data.objects[n], fo8)
        p_.keyframe_insert("location", frame=fo8 - 10 + k * 2)
        edge = Vector((s0.x, (YG - 1.3) if side > 0 else (YB + 1.3), 0.0))
        p_.location = edge
        p_.keyframe_insert("location", frame=fo8 + k * 2)
        Hm.walk(p_, edge, (dst[0], dst[1], 0.0), fo8 + k * 2, C.start(8) + 14 + k * 2, step=9)
        # 걸어온 뒤 가운데(악수한 두 사람)를 보게
        face = Vector((0, 0, 0)) - Vector((dst[0], dst[1], 0))
        p_.rotation_euler.z = math.atan2(face.x, -face.y)
        p_.keyframe_insert("rotation_euler", frame=C.start(8) + 20 + k * 2)
    # 담배 통: 프리츠 손 → 토미 손 / 초콜릿: 토미 → 프리츠
    tin = gift("Tin", "tin", (0.25, 0.55, 1.05))
    choc = gift("Choco", "choc", (0.25, -0.55, 1.05))
    f_tin, f_ch = C.word(8, "담배"), C.word(8, "초콜릿")
    for o, a, b_, f in [(tin, (0.25, 0.55, 1.05), (0.25, -0.45, 1.05), f_tin), (choc, (0.25, -0.55, 1.05), (0.25, 0.45, 1.05), f_ch)]:
        M.hide_until(o, f - 6)
        o.location = a
        o.keyframe_insert("location", frame=f - 4)
        o.location = (a[0], (a[1] + b_[1]) / 2, a[2] + 0.12)
        o.keyframe_insert("location", frame=f + 4)
        o.location = b_
        o.keyframe_insert("location", frame=f + 12)
        M.hide_from(o, C.start(9) + 2)
    for p_ in (tommy, fritz):
        Hm.pose(p_, "carry", f_tin - 6)
        Hm.pose(p_, "carry", f_ch + 14)
        Hm.pose(p_, "stand", f_ch + 24)
    fb = C.word(8, "묻었")
    crosses = []
    for k, (x, y) in enumerate([(-3.2, 4.2), (-1.9, 4.9), (-4.4, 3.5)]):
        cr = cross(f"Cross{k}", Vector((x, y, 0.0)))
        cr.scale = (1, 1, 0.001)
        cr.keyframe_insert("scale", frame=fb - 4 + 4 * k)
        cr.scale = (1, 1, 1)
        cr.keyframe_insert("scale", frame=fb + 8 + 4 * k)
        crosses.append(cr)
    # 묻는 사람들은 무릎 꿇음
    Hm.pose(B[1], "kneel", fb)
    Hm.pose(G[2], "kneel", fb)
    Hm.pose(B[1], "stand", C.end(8) + 6)
    Hm.pose(G[2], "stand", C.end(8) + 6)

    # ---- 공 ----
    ball = football(Vector((1.4, -0.6, 0.11)))
    kicker, catcher = B[3], G[4]
    fk = C.word(9, "공을")
    Hm.pose(kicker, "stand", fk - 8)
    Hm.pose(kicker, "kick", fk)
    Hm.pose(kicker, "stand", fk + 14)
    Hm.pose(catcher, "stand", fk + 6)
    Hm.pose(catcher, "hand_out", fk + 18, {"upper_arm.L": (-50, 0, 0)})
    Hm.pose(catcher, "stand", C.end(9) + 6)
    # 공은 처음부터 무인지대에 있다가 차는 순간 날아감
    ball.location = (1.4, -0.6, 0.11)
    kicker.keyframe_insert("location", frame=fk - 16)
    kicker.location = Vector((1.4, -1.05, 0.0))
    kicker.rotation_euler.z = math.pi  # 공을 독일 병사 쪽(+Y)으로 참
    kicker.keyframe_insert("location", frame=fk - 6)
    kicker.keyframe_insert("rotation_euler", frame=fk - 6)
    ball.keyframe_insert("location", frame=fk + 1)
    ball.location = (2.0, 0.6, 0.9)
    ball.keyframe_insert("location", frame=fk + 8)
    ball.location = (2.6, 1.7, 1.0)
    ball.keyframe_insert("location", frame=fk + 16)
    ball.location = (2.4, -0.4, 0.11)
    ball.keyframe_insert("location", frame=fk + 30)

    # ---- ① 10만 명: 긴 전선을 따라 무인지대에 나온 수많은 병사 ----
    protos = crowd_proto()
    crowd = []
    f10 = C.start(10)
    for k, pr in enumerate(protos):
        me = bpy.data.meshes.new(f"CrowdPts{k}")
        pts = []
        for i in range(700):
            x = rnd.uniform(-85, 85)
            if abs(x) < 9:
                continue
            pts.append((x, rnd.uniform(-7, 7) + (1.2 if k else -1.2), 0.0))
        me.from_pydata(pts, [], [])
        o = bpy.data.objects.new(f"Crowd{k}", me)
        bpy.context.collection.objects.link(o)
        o.instance_type = "VERTS"
        pr.parent = o
        pr.location = (0, 0, 0)
        crowd.append(o)
        M.hide_until(o, f10 - 2)
        M.hide_until(pr, f10 - 2)
        M.hide_from(o, C.word(11, "명령"))
        M.hide_from(pr, C.word(11, "명령"))

    # ---- ③ 다시 전쟁: 모두 참호로 돌아가 총을 겨눔 (붉은 조준선) ----
    back = C.start(11) + 6
    for p_ in B + G:
        if p_ in (tommy, fritz) or any(p_ is o for o, _ in others) or p_ is kicker or p_ is catcher:
            Hm.pose(p_, "stand", back - 1)
            home = Vector((p_.location.x, (YG - 0.5) if p_.name.startswith("Ger") else (YB + 0.5), STEP))
            p_.keyframe_insert("location", frame=back)
            p_.location = home
            p_.keyframe_insert("location", frame=f_war - 4)
            p_.rotation_euler.z = 0.0 if p_.name.startswith("Ger") else math.pi
            p_.keyframe_insert("rotation_euler", frame=f_war - 4)
            for n in Hm.rifle_parts(p_):
                M.hide_until(bpy.data.objects[n], f_war - 4)
    red = M.emit_mat("AimLine", (1.0, 0.12, 0.08), 6.0)
    fa = C.word(12, "겨눴")
    aims = []
    for p_ in B + G:
        Hm.pose(p_, "stand", fa - 10)
        Hm.pose(p_, "aim", fa - 2)
        ger = p_.name.startswith("Ger")
        x = p_.location.x
        a0 = Vector((x, (YG - 1.2) if ger else (YB + 1.2), 0.9))
        a1 = Vector((x + rnd.uniform(-2, 2), (YB + 1.0) if ger else (YG - 1.0), 0.8))
        ln = M.arc(a0, a1, 0.0, f"Aim{p_.name}", red, width=0.02)
        M.draw_on(ln, fa, fa + 10)
        M.hide_from(ln, f_night)
        aims.append(ln)
    lib.flashes([Vector((rnd.uniform(-20, 20), 40, 3)) for _ in range(3)], [fa + 12, fa + 22, fa + 34],
                energy=30000, color=(1.0, 0.5, 0.25), dur=4)
    # 결말: 밤의 무인지대에 남은 공만 금색으로
    ball_glow = M.emit_mat("BallGlow", (1.0, 0.82, 0.3), 3.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.3, minor_radius=0.015, location=(2.4, -0.4, 0.02))
    bring2 = bpy.context.object
    bring2.name = "BallRing2"
    bring2.data.materials.append(ball_glow)
    M.pop_in(bring2, C.word(13, "조용한"))

    # ---- 카메라 (한 공간에서 이어서) ----
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=32)
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.collection.objects.link(aim)
    cam.constraints.clear()
    trc = cam.constraints.new("TRACK_TO")
    trc.target = aim
    trc.track_axis = "TRACK_NEGATIVE_Z"
    trc.up_axis = "UP_Y"
    V = Vector
    T = 15
    st = [
        (1, V((3.0, -4.2, 1.6)), V((1.4, -0.6, 0.25)), 36),                  # 0 무인지대의 공
        (C.start(1) + 3, V((-12.0, -34.0, 24.0)), V((-1.0, 0.0, -3.0)), 30),  # 1 참호 사이 거리
        (C.start(2) + 3, V((3.0, 4.5, 1.9)), V((0.0, YG - 1, 0.1)), 32),     # 2 독일군 트리
        (C.start(3) + 3, V((9.0, -27.0, 15.0)), V((0.0, 1.5, -2.0)), 30),     # 3 노래
        (C.start(4) + 3, V((7.0, -25.0, 13.0)), V((0.0, 0.5, -2.0)), 30),   # 4 답가
        (C.start(5) + 3, V((1.6, -3.0, 1.8)), V((-0.8, -9.5, 0.9)), 40),      # 5 빈손 토미 (앞모습)
        (C.start(6) + 3, V((1.3, 1.2, 1.7)), V((-0.3, -4.5, 1.0)), 38),      # 6 총성 0
        (C.start(7) + 3, V((3.3, -0.6, 1.55)), V((0.0, 0.0, 1.2)), 36),      # 7 악수 (옆)
        (C.start(8) + 3, V((5.5, -4.0, 3.2)), V((0.0, 0.3, 0.5)), 30),       # 8 선물·묘비
        (C.start(9) + 3, V((-3.0, -5.0, 1.8)), V((1.8, 0.0, 0.5)), 32),       # 9 공
        (C.start(10) + 3, V((0.0, -70.0, 42.0)), V((0.0, 6.0, -8.0)), 28),   # 10 긴 전선 10만 명
        (C.start(11) + 3, V((0.0, -52.0, 30.0)), V((0.0, 4.0, -6.0)), 28),  # 11 명령 아님
        (C.start(12) + 3, V((11.0, -24.0, 12.0)), V((0.0, 1.0, -2.0)), 30),  # 12 다시 총을
        (C.start(13) + 3, V((3.6, -3.8, 1.2)), V((2.4, -0.4, 0.2)), 34),     # 13 남은 공
        (frames, V((6.0, -9.0, 3.2)), V((2.0, 0.0, 0.4)), 30),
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

    # ==== 초반 훅 (0~5.5초, 2026-12-15 사용자 지시: 이탈 막는 강한 시작) ====
    # 1) "서로 총을 겨누던 적군이" — 양쪽 참호가 동시에 조준, 붉은 조준선이 카메라 쪽으로 (독일 병사 얼굴 정면)
    # 2) "함께 공을 찼습니다" — 아침 햇빛으로 바뀌며 영국·독일 병사가 공을 주고받음 (반전)
    # 훅 키프레임은 모두 다음 문장 시작(카메라 1번 자리 도착) 전에 끝나고, 그 뒤 프레임은 예전과 같음
    HE = C.start(1)
    w_aim, w_tog, w_ball = C.word(0, "총을"), C.word(0, "함께"), C.word(0, "공을")
    for p_ in G + B:
        Hm.pose(p_, "aim", 1)
        Hm.pose(p_, "aim", w_tog - 6)
        Hm.pose(p_, "stand", w_tog + 4)
        Hm.pose(p_, "stand", HE - 6)
    hred = M.emit_mat("HookAim", (1.0, 0.1, 0.06), 3.0)
    for p_ in G + B:
        ger = p_.name.startswith("Ger")
        x = p_.location.x
        a0 = Vector((x + (0.3 if ger else -0.3), (YG - 1.3) if ger else (YB + 1.3), 0.55))  # 총구 높이
        a1 = Vector((x + rnd.uniform(-0.6, 0.6), (YG - 13.0) if ger else (YB + 13.0), 0.5))  # 조준 방향만 보여 주는 짧은 선
        ln = M.arc(a0, a1, 0.0, f"HookAim{p_.name}", hred, width=0.015)
        M.draw_on(ln, w_aim - 4 + (hash(p_.name) % 6), w_aim + 8 + (hash(p_.name) % 6))
        M.hide_from(ln, w_tog)
    lib.flashes([Vector((-6, 30, 2)), Vector((8, -32, 2))], [w_aim + 10, C.word(0, "적군") + 2], energy=5000,
                color=(1.0, 0.45, 0.2), dur=3)
    # 조명: 밤 → (함께) 아침 햇빛 → 다음 문장 전에 다시 밤 (예전 키와 같은 값)
    for f, (me, de, wc) in [(w_tog - 4, (1.6, 0.0, (0.04, 0.06, 0.12))), (w_tog + 6, (0.2, 3.6, (0.5, 0.55, 0.62))),
                            (HE - 8, (0.2, 3.6, (0.5, 0.55, 0.62))), (HE + 2, (1.6, 0.0, (0.04, 0.06, 0.12)))]:
        moon.data.energy = me
        day.data.energy = de
        moon.data.keyframe_insert("energy", frame=f)
        day.data.keyframe_insert("energy", frame=f)
        wbg.inputs["Color"].default_value = (*wc, 1)
        wbg.inputs["Color"].keyframe_insert("default_value", frame=f)
    # 두 병사와 공 (훅 동안만 보임)
    huk = Hm.human("HookUK", "uk", loc=(0.3, -1.15, 0.0), rot_z=math.atan2(0.45, -1.0), skin=(0.8, 0.6, 0.47))
    hde = Hm.human("HookDE", "de", loc=(0.3, 1.15, 0.0), rot_z=math.atan2(0.45, 1.0), skin=(0.78, 0.58, 0.45))
    hb = football(Vector((0.42, 0.78, 0.11)))
    hb.name = "HookBall"
    for o in (huk, hde, hb):
        M.hide_until(o, w_tog - 6)
        M.hide_from(o, HE + 3)
    Hm.pose(hde, "stand", w_tog - 6)
    Hm.pose(huk, "wave", w_tog)
    Hm.pose(huk, "stand", w_ball - 10)
    Hm.pose(hde, "stand", w_ball - 6)
    Hm.pose(hde, "kick", w_ball)
    Hm.pose(hde, "stand", w_ball + 12)
    Hm.pose(huk, "hand_out", w_ball + 10, {"upper_arm.L": (-60, 0, 0)})
    Hm.pose(huk, "wave", HE - 10)
    Hm.pose(hde, "wave", HE - 8)
    hb.keyframe_insert("location", frame=w_ball)
    hb.location = (0.45, 0.0, 0.75)
    hb.keyframe_insert("location", frame=w_ball + 7)
    hb.location = (0.42, -0.75, 0.35)
    hb.keyframe_insert("location", frame=w_ball + 14)
    hb.location = (0.42, -0.8, 0.11)
    hb.keyframe_insert("location", frame=w_ball + 20)
    # 예전 무인지대 공은 훅 동안 숨김 (뒤는 그대로)
    ball.hide_render = True
    ball.keyframe_insert("hide_render", frame=1)
    ball.hide_render = False
    ball.keyframe_insert("hide_render", frame=HE + 3)
    # 카메라: 0번 자리와 1번 자리로 떠나기 전 머무는 키를 훅 위치로 덮어씀
    hold1 = max(2, min(C.start(1) + 3 - T, C.end(0)), C.start(1) + 3 - 2 * T)
    _cam_station(cam, aim, 1, V((2.4, 10.6, 0.9)), V((0.9, 13.5, 0.75)), lens=30)
    _cam_station(cam, aim, w_tog - 8, V((2.0, 11.4, 0.9)), V((0.9, 13.5, 0.75)), lens=34)
    _cam_station(cam, aim, w_tog + 2, V((5.2, -1.6, 1.5)), V((0.3, 0.1, 1.0)), lens=30)
    _cam_station(cam, aim, hold1, V((4.6, -1.4, 1.4)), V((0.3, 0.1, 1.0)), lens=32)

    bpy.context.scene["checks"] = json.dumps([
        [C.word(0, "총을") + 12, ["Ger3Head"]], [C.word(0, "공을") + 8, ["HookBall", "HookUKHead"]],
        [fm + 12, ["Measure"]], [ft + 20, ["Tree2", "Ger3Head"]], [fs + 30, ["SongG1"]],
        [fr_ + 14, ["SongB1"]], [C.end(5), ["Brit2Head"]], [C.end(6) - 2, ["Brit2Head"]], [C.word(7, "악수") + 8, ["Brit2", "Ger3"]],
        [fb + 16, ["Cross0", "Ger2"]], [fk + 10, ["Ball", "Brit3"]], [C.end(10) - 6, ["Crowd0"]],
        [fa + 12, ["AimGer3", "Ger3Head"]], [C.word(13, "조용한") + 6, ["Ball"]]])
    return 1, frames


SHOTS6 = {"ep06_truce": ep06_truce}
