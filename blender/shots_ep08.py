"""8편 '미친 잭' 잭 처칠 — 한 공간 안 세 구역을 카메라가 이어서 날아다님(ep08_madjack). 1단위 = 1m.

구역: H(원점) 초반 훅 밤 전장 · F(x=40) 1940 프랑스 담장과 길 · S(x=80) 1943 살레르노 언덕 마을
초반 훅 (초반 훅 표준):
  0~3초  포연·예광탄이 카메라 쪽으로 쏟아지는 밤, 그 사이를 뚫고 걸어오는 장교(앞모습)
  3~6초  '칼과'·'활'·'백파이프'에 맞춰 장검·장궁·백파이프가 하나씩 빛남 = 총의 전쟁에 든 무기 공개(반전)
설명: 활 1발(궤적) → 정찰대 멈춤 / 장검과 부하 1명 → 보초 하나씩 손 듦 → 포로 42명(6×7 줄) → 무기·수레 끌고 내려옴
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

V = Vector
FX, SX = 40.0, 80.0


def ground():
    m = bpy.data.materials.new("Field")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.95
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.3
    n.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.11, 0.09, 0.06, 1)
    ramp.color_ramp.elements[1].color = (0.2, 0.22, 0.1, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.5
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=400, location=(40, 0, 0))
    g = bpy.context.object
    g.name = "Ground"
    g.data.materials.append(m)


def box(name, c, s, m_, rot=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object
    o.name = name
    o.scale = s
    o.rotation_euler.z = rot
    o.data.materials.append(m_)
    return o


def house(name, loc, rot=0.0, w=5.0, d=4.0, h=3.2):
    wall = lib.mat("Stucco", (0.62, 0.55, 0.44), rough=0.9)
    roof = lib.mat("Tile", (0.45, 0.2, 0.12), rough=0.8)
    box(name, (loc.x, loc.y, h / 2), (w, d, h), wall, rot)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=max(w, d) * 0.78, depth=1.4, location=(loc.x, loc.y, h + 0.7))
    r = bpy.context.object
    r.rotation_euler.z = rot + math.pi / 4
    r.scale = (1.0, d / w, 1)
    r.data.materials.append(roof)
    dark = lib.mat("Window", (0.03, 0.03, 0.03), rough=0.4)
    for k in (-1, 1):  # 창 (앞면 = -Y)
        box(name + f"Win{k}", (loc.x + k * w * 0.25, loc.y - d / 2 - 0.01, h * 0.6), (0.6, 0.02, 0.7), dark, rot)


class at_origin:
    """뼈에 소품을 붙이는 동안 사람을 원점·정면으로 잠시 옮김 (붙이는 계산이 원점 기준이라야 맞음)"""

    def __init__(self, arm):
        self.arm = arm

    def __enter__(self):
        self.loc, self.rot = self.arm.location.copy(), self.arm.rotation_euler.copy()
        self.arm.location = (0, 0, 0)
        self.arm.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()

    def __exit__(self, *a):
        self.arm.location, self.arm.rotation_euler = self.loc, self.rot
        bpy.context.view_layer.update()


# ---- 무기·소품 (실제 모양) ----
def claymore(name, arm):
    """바구니 손잡이 장검: 곧은 칼날 + 십자 가드 + 바구니 모양 손 보호대 + 둥근 폼멜 (손에서 위로 세움)"""
    steel = M.emit_mat(name + "Steel", (0.78, 0.8, 0.84), 0.0)
    steel.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.9
    steel.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.25
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = (-0.245, -0.07, 0.82)  # 오른손 (사람을 원점에 둔 상태에서 붙임 — at_origin)
    root.rotation_euler = (math.pi, 0, 0)  # 칼날이 손끝 방향으로 (팔을 들면 칼이 위로 섬)
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    bl = bpy.context.object
    bl.name = "ClaymoreBlade"
    bl.scale = (0.045, 0.008, 0.85)
    parts.append(bl)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.032, depth=0.08, location=(0, 0, 0.965))
    tip = bpy.context.object
    tip.name = "ClaymoreGlowTip"
    tip.scale = (1, 0.25, 1)
    parts.append(tip)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.075, location=(0, 0, 0.04))  # 바구니
    bk = bpy.context.object
    bk.scale = (1.0, 0.8, 0.75)
    parts.append(bk)
    wire = bk.modifiers.new("w", "WIREFRAME")
    wire.thickness = 0.008
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.016, depth=0.14, location=(0, 0, -0.05))
    grip = bpy.context.object
    grip.data.materials.append(lib.mat(name + "Grip", (0.1, 0.06, 0.03)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.025, location=(0, 0, -0.13))
    pm = bpy.context.object
    parts.append(pm)
    for o in parts:
        o.data.materials.append(steel)
    for o in parts + [grip]:
        o.parent = root
    Hm._bone_attach(root, arm, "hand.R")
    return root, steel


def longbow(name, arm):
    """장궁: 사람 키만 한 활대(휜 막대) + 시위, 등에 비스듬히 멤"""
    wood = M.emit_mat(name + "Wood", (0.42, 0.26, 0.1), 0.0)
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    cu = bpy.data.curves.new(name + "Stave", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.014
    sp = cu.splines.new("POLY")
    pts = [(0.0, 0.03 * math.sin(math.pi * t), -0.85 + 1.7 * t) for t in [i / 16 for i in range(17)]]
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1)
    stave = bpy.data.objects.new(name + "Stave", cu)
    bpy.context.collection.objects.link(stave)
    cu.materials.append(wood)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.003, depth=1.7, location=(0, 0.0, 0))
    string = bpy.context.object
    string.data.materials.append(lib.mat(name + "String", (0.85, 0.82, 0.7)))
    stave.parent = root
    string.parent = root
    root.location = (0.0, 0.14, 1.15)
    root.rotation_euler = (0, math.radians(32), 0)
    Hm._bone_attach(root, arm, "spine")
    return root, wood


def bagpipe(name, arm):
    """백파이프: 타탄 천 가방 + 드론 관 3개(어깨 위로) + 챈터(아래로) — 왼팔에 낌"""
    tartan = bpy.data.materials.new(name + "Tartan")
    tartan.use_nodes = True
    nt = tartan.node_tree
    p = nt.nodes["Principled BSDF"]
    ck = nt.nodes.new("ShaderNodeTexChecker")
    ck.inputs["Scale"].default_value = 12
    ck.inputs["Color1"].default_value = (0.5, 0.04, 0.04, 1)
    ck.inputs["Color2"].default_value = (0.05, 0.15, 0.08, 1)
    nt.links.new(ck.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Emission Color"].default_value = (1.0, 0.6, 0.3, 1)
    p.inputs["Emission Strength"].default_value = 0.0
    black = lib.mat(name + "Drone", (0.06, 0.05, 0.04), rough=0.4)
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = (0.2, -0.08, 1.22)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, location=(0, 0, 0))
    bag = bpy.context.object
    bag.scale = (0.6, 1.0, 0.75)
    bag.data.materials.append(tartan)
    bpy.ops.object.shade_smooth()
    parts = [bag]
    for k, (dx, ln) in enumerate([(-0.02, 0.5), (0.03, 0.38), (0.07, 0.38)]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.012, depth=ln, location=(dx, 0.12, 0.1 + ln / 2))
        d = bpy.context.object
        d.rotation_euler = (math.radians(28), math.radians(10 + 8 * k), 0)  # 왼쪽 어깨 뒤로 넘어감
        d.data.materials.append(black)
        parts.append(d)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.012, depth=0.32, location=(-0.06, -0.12, -0.2))
    ch = bpy.context.object
    ch.rotation_euler = (math.radians(20), 0, math.radians(15))
    ch.data.materials.append(black)
    parts.append(ch)
    for o in parts:
        o.parent = root
    Hm._bone_attach(root, arm, "spine")
    return root, tartan


def glow(mat_, f, peak=8.0, rest=0.0, hold=14):
    e = mat_.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for ff, v in [(f - 1, rest), (f + 3, peak), (f + hold, rest + 0.8)]:
        e.default_value = v
        e.keyframe_insert("default_value", frame=ff)
    if mat_.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value[0] < 0.01:
        mat_.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.85, 0.5, 1)


def ep08_madjack(frames=1700, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep08-madjack", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(8)
    lib.world((0.03, 0.04, 0.08), 1.0)
    ground()

    # ---- 조명: 밤 전장(차갑게 + 주황 섬광) → 프랑스 해 질 녘 → 살레르노 밤 → 새벽(따뜻함) ----
    moon = lib.sun(rot=(math.radians(55), 0, math.radians(160)), energy=2.6, color=(0.55, 0.65, 1.0), angle=2)
    day = lib.sun(rot=(math.radians(72), 0, math.radians(-50)), energy=0.0, color=(1.0, 0.75, 0.45), angle=4)
    wbg = bpy.context.scene.world.node_tree.nodes["Background"]
    keys = [(1, (2.6, 0.0, (0.04, 0.05, 0.1))), (C.start(3) - 6, (2.6, 0.0, (0.04, 0.05, 0.1))),
            (C.start(3) + 8, (0.3, 2.6, (0.35, 0.28, 0.25))), (C.start(6) - 6, (0.3, 2.6, (0.35, 0.28, 0.25))),
            (C.start(6) + 8, (2.6, 0.0, (0.04, 0.05, 0.1))), (C.start(9) - 4, (2.6, 0.0, (0.04, 0.05, 0.1))),
            (C.start(9) + 14, (0.2, 3.6, (0.5, 0.45, 0.42))), (frames, (0.2, 4.0, (0.55, 0.45, 0.4)))]
    for f, (me, de, wc) in keys:
        moon.data.energy = me
        day.data.energy = de
        moon.data.keyframe_insert("energy", frame=f)
        day.data.keyframe_insert("energy", frame=f)
        wbg.inputs["Color"].default_value = (*wc, 1)
        wbg.inputs["Color"].keyframe_insert("default_value", frame=f)

    # ---- 잭 처칠 (코만도 베레모, 장검·장궁·백파이프) ----
    jack = Hm.human("Jack", "ukcdo", loc=(0, 5.5, 0), rot_z=0.0, coat=False, skin=(0.82, 0.62, 0.5))
    with at_origin(jack):
        sword, sword_m = claymore("Claymore", jack)
        bow, bow_m = longbow("Longbow", jack)
        pipes, pipe_m = bagpipe("Bagpipe", jack)

    # ==== 초반 훅: 예광탄 사이로 걸어오는 장교 → 무기 셋 공개 ====
    Hm.walk(jack, (0.0, 5.5, 0.0), (0.0, 2.4, 0.0), 1, C.start(1) - 4, step=12)
    jack.rotation_euler.z = 0.0
    CARRY = {"upper_arm.R": (-25, 0, 10), "forearm.R": (-55, 0, 0)}  # 걸을 때 칼끝이 땅에 닿지 않게 비스듬히 듦
    for k, f in enumerate(range(1, C.start(1) - 3, 12)):
        Hm.pose(jack, "walk_a" if k % 2 == 0 else "walk_b", f, CARRY)
    tracer = M.emit_mat("Tracer", (1.0, 0.55, 0.15), 30.0)
    for i in range(26):
        a = V((rnd.uniform(-10, 10), rnd.uniform(30, 45), rnd.uniform(0.8, 3.2)))
        side = 1 if i % 2 else -1  # 카메라 양옆을 스치게
        b = V((side * rnd.uniform(1.2, 3.0), -4.0, rnd.uniform(0.6, 2.6)))
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.025, depth=1.6, location=a)
        t = bpy.context.object
        t.name = f"Tracer{i}"
        t.data.materials.append(tracer)
        d = b - a
        t.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        f0 = 1 + int(i * (C.start(1) + 20) / 26)
        M.hide_until(t, f0)
        t.keyframe_insert("location", frame=f0)
        t.location = b
        t.keyframe_insert("location", frame=f0 + 9)
        M.hide_from(t, f0 + 10)
    blast = M.emit_mat("Blast", (1.0, 0.45, 0.12), 10.0)
    flash_pts, flash_f = [], []
    for k, (x, y) in enumerate([(-4, 14), (5, 18), (-2, 24), (6, 12)]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.2, location=(x, y, 0.6))
        e = bpy.context.object
        e.name = f"Boom{k}"
        e.data.materials.append(blast)
        f0 = 4 + k * 22
        e.scale = (0.001,) * 3
        e.keyframe_insert("scale", frame=f0)
        e.scale = (1.4,) * 3
        e.keyframe_insert("scale", frame=f0 + 4)
        e.scale = (0.001,) * 3
        e.keyframe_insert("scale", frame=f0 + 16)
        flash_pts.append(V((x, y, 2.5)))
        flash_f.append(f0 + 2)
    lib.flashes(flash_pts, flash_f, energy=40000, color=(1.0, 0.5, 0.2), dur=5)
    craters = lib.mat("Crater", (0.07, 0.06, 0.05), rough=0.95)
    for i in range(16):
        bpy.ops.mesh.primitive_torus_add(major_radius=rnd.uniform(0.7, 1.6), minor_radius=0.2,
                                         location=(rnd.uniform(-10, 10), rnd.uniform(4, 40), 0.02))
        c_ = bpy.context.object
        c_.scale.z = 0.4
        c_.data.materials.append(craters)
    # 무기 셋을 말하는 순간에 하나씩 빛냄
    f_sw, f_bw, f_bp = C.word(1, "칼과"), C.word(1, "활"), C.word(1, "백파이프")
    Hm.pose(jack, "stand", C.start(1) - 2)
    SW = {"upper_arm.R": (-40, 0, 12), "forearm.R": (-100, 0, 0)}  # 장검을 얼굴 앞에 곧추세움
    Hm.pose(jack, "stand", f_sw, SW)
    Hm.pose(jack, "stand", C.end(2), SW)
    Hm.pose(jack, "stand", C.end(2) + 10)
    glow(sword_m, f_sw, 10.0)
    glow(bow_m, f_bw, 8.0)
    glow(pipe_m, f_bp, 3.0)

    # ==== F: 1940 프랑스 — 담장 뒤에서 장궁 한 발 ====
    brick = lib.mat("Brick", (0.45, 0.2, 0.13), rough=0.9)
    box("Wall", (FX - 1.0, 1.0, 0.6), (6.0, 0.4, 1.2), brick)
    box("Tower", (FX - 4.5, 3.0, 3.0), (2.4, 2.4, 6.0), brick)
    box("Road", (FX + 4, 14, 0.01), (30, 3.0, 0.02), lib.mat("RoadDust", (0.36, 0.32, 0.25), rough=0.95))
    patrol = []
    for k in range(4):
        g = Hm.human(f"Patrol{k}", "de2", loc=(FX + 12 + k * 1.6, 14.0, 0), rifle=True, coat=False, lod=1,
                     skin=(0.8 - 0.03 * k, 0.6, 0.47))
        patrol.append(g)
    f_near = C.word(3, "다가오")
    for k, g in enumerate(patrol):
        Hm.walk(g, (FX + 12 + k * 1.6, 14.0, 0.0), (FX + 4.5 + k * 1.6, 14.0, 0.0), C.start(3) - 10, f_near + 12, step=10)
    # 잭은 F 담장 뒤로 (H에서 F로 순간 이동 — 그 사이 카메라가 하늘로 이동해 보이지 않음)
    jack.keyframe_insert("location", frame=C.start(3) - 8)
    jack.location = V((FX - 1.2, 0.4, 0.0))
    jack.keyframe_insert("location", frame=C.start(3) - 7)
    jack.rotation_euler.z = math.pi  # 정찰대 쪽(+Y)을 봄
    jack.keyframe_insert("rotation_euler", frame=C.start(3) - 7)
    f_draw, f_shot = C.word(4, "활을"), C.word(4, "신호")
    Hm.pose(jack, "stand", f_draw - 8)
    Hm.pose(jack, "aim", f_draw, {"upper_arm.L": (-88, 0, 0), "forearm.L": (0, 0, 0),
                                  "upper_arm.R": (-80, 0, 30), "forearm.R": (-110, 0, 0)})
    Hm.pose(jack, "aim", f_shot, {"upper_arm.L": (-88, 0, 0), "forearm.L": (0, 0, 0),
                                  "upper_arm.R": (-80, 0, 30), "forearm.R": (-110, 0, 0)})
    Hm.pose(jack, "stand", f_shot + 12)
    # 활을 손에 든 것처럼: 등의 활은 숨기고 손 앞에 세운 활을 보임
    hand_bow = bpy.data.objects.new("BowInHand", None)
    bpy.context.collection.objects.link(hand_bow)
    cu = bow.children[0].data.copy()
    hb = bpy.data.objects.new("BowInHandStave", cu)
    bpy.context.collection.objects.link(hb)
    hb.parent = hand_bow
    hb.rotation_euler = (0, 0, math.pi / 2)
    hand_bow.location = (FX - 1.2, 1.15, 1.42)
    M.hide_until(hand_bow, f_draw)
    M.hide_from(hand_bow, f_shot + 14)
    M.hide_from(bow, f_draw)
    M.hide_until(bow, f_shot + 14)
    arrow_m = M.emit_mat("ArrowTrail", (1.0, 0.85, 0.4), 6.0)
    leader = patrol[0]
    tgt = V((FX + 4.5, 14.0, 1.3))
    arc = M.arc(V((FX - 1.2, 1.3, 1.45)), tgt, 2.2, "ArrowPath", arrow_m, width=0.02)
    M.draw_on(arc, f_shot, f_shot + 14)
    M.hide_from(arc, C.start(6))
    # 쓰러진 정찰대장 (엎드림), 나머지는 멈춰 웅크림
    leader.keyframe_insert("rotation_euler", frame=f_shot + 14)
    leader.rotation_euler.x = math.radians(-88)
    leader.keyframe_insert("rotation_euler", frame=f_shot + 22)
    leader.keyframe_insert("location", frame=f_shot + 14)
    leader.location.z = 0.12
    leader.keyframe_insert("location", frame=f_shot + 22)
    for g in patrol[1:]:
        Hm.pose(g, "stand", f_shot + 12)
        Hm.pose(g, "crouch", f_shot + 20)
    ring_m = M.emit_mat("OneShot", (1.0, 0.82, 0.35), 4.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.9, minor_radius=0.03, location=(FX + 4.5, 14.0, 0.05))
    one = bpy.context.object
    one.name = "OneShotRing"
    one.data.materials.append(ring_m)
    M.pop_in(one, C.word(5, "유일"))
    M.hide_from(one, C.start(6))

    # ==== S: 1943 살레르노 언덕 마을 ====
    for k, (dx, dy, r) in enumerate([(-6, 10, 0.1), (5, 12, -0.15), (-1, 17, 0.05), (8, 18, 0.2), (-8, 19, -0.1)]):
        house(f"House{k}", V((SX + dx, dy, 0)), r)
    cpl = Hm.human("Corporal", "ukcdo", loc=(SX - 2.0, -8.0, 0), rifle=True, coat=False, skin=(0.8, 0.6, 0.46))
    M.hide_until(cpl, C.start(7) - 10)
    jack.keyframe_insert("location", frame=C.start(6) - 8)
    jack.location = V((SX - 1.0, -8.0, 0.0))
    jack.keyframe_insert("location", frame=C.start(6) - 7)
    jack.rotation_euler.z = math.pi
    jack.keyframe_insert("rotation_euler", frame=C.start(6) - 7)
    f_in = C.word(7, "적진")
    Hm.walk(jack, (SX - 1.0, -8.0, 0.0), (SX - 0.6, 4.0, 0.0), C.start(7) + 2, C.end(7) + 4, step=10)
    for k, f in enumerate(range(C.start(7) + 2, C.end(7) + 5, 10)):
        Hm.pose(jack, "walk_a" if k % 2 == 0 else "walk_b", f, {"upper_arm.R": (-25, 0, 10), "forearm.R": (-55, 0, 0)})
    Hm.walk(cpl, (SX - 2.0, -8.6, 0.0), (SX - 1.8, 3.2, 0.0), C.start(7) + 2, C.end(7) + 4, step=10)
    for p_ in (jack, cpl):
        p_.rotation_euler.z = math.pi
        p_.keyframe_insert("rotation_euler", frame=C.start(7) + 2)
    Hm.pose(jack, "stand", C.end(7) + 6, {"upper_arm.R": (-70, 0, 0), "forearm.R": (0, 0, 0)})  # 칼을 앞으로
    sentries = []
    for k, (dx, dy) in enumerate([(-3.0, 7.0), (2.5, 7.5), (0.2, 9.5)]):
        s_ = Hm.human(f"Sentry{k}", "de2", loc=(SX + dx, dy, 0), rot_z=math.pi * 0.0, rifle=True, coat=False, lod=1,
                      skin=(0.78, 0.6, 0.46))
        sentries.append(s_)
    caps = [C.word(8, "보초"), C.word(8, "하나씩"), C.word(8, "항복")]
    for s_, f in zip(sentries, caps):
        Hm.pose(s_, "stand", f - 4)
        Hm.pose(s_, "hands_up", f + 2)
        for n in Hm.rifle_parts(s_):
            M.hide_from(bpy.data.objects[n], f + 2)
    # ==== 새벽: 포로 42명 (6줄 × 7명) ====
    f42 = C.word(9, "사십이")
    pris = []
    for i in range(42):
        r_, c_ = divmod(i, 7)
        p_ = Hm.human(f"Pow{i}", "de2", loc=(SX - 3.6 + c_ * 1.2, 9.0 + r_ * 1.1, 0), coat=False, lod=1,
                      skin=(0.8 - 0.02 * (i % 4), 0.6, 0.46))
        Hm.pose(p_, "hands_up", 1)
        M.hide_until(p_, f42 - 18 + (i % 14))
        pris.append(p_)
    for s_ in sentries:
        M.hide_from(s_, f42 - 18)
    # 포로는 잭 쪽(-Y)을 봄 = 카메라 쪽 앞모습. 잭은 옆에서 포로를 봄
    jack.keyframe_insert("location", frame=C.start(9))
    jack.location = V((SX - 5.5, 6.0, 0.0))
    jack.keyframe_insert("location", frame=C.start(9) + 14)
    jack.rotation_euler.z = math.atan2(1.0, 0.6)
    jack.keyframe_insert("rotation_euler", frame=C.start(9) + 14)
    Hm.pose(jack, "stand", C.start(9) + 14)
    # ==== 무기·부상자 수레를 끌고 내려옴 (줄 전체가 카메라 쪽으로) ====
    col = bpy.data.objects.new("Column", None)
    bpy.context.collection.objects.link(col)
    wood = lib.mat("Cart", (0.35, 0.22, 0.1), rough=0.85)
    cart = box("CartBed", (SX, 7.6, 0.75), (1.4, 2.0, 0.3), wood)
    for k, dx in enumerate((-0.78, 0.78)):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.05, location=(SX + dx, 7.6, 0.45),
                                         rotation=(0, math.radians(90), 0))
        w_ = bpy.context.object
        w_.name = f"Wheel{k}"
        w_.data.materials.append(wood)
        w_.parent = cart
        w_.location = (dx / 1.4, 0, (0.45 - 0.75) / 0.3)
        w_.scale = (1 / 1.4, 1 / 2.0, 1 / 0.3)
    hurt = Hm.human("Wounded", "de2", loc=(SX, 7.6, 0.95), coat=False, lod=1)
    hurt.rotation_euler = (math.radians(-90), 0, 0)
    hurt.location = (SX, 8.4, 1.0)
    f_cart = C.word(10, "수레")
    for o in (cart, hurt):
        M.hide_until(o, f_cart - 4)
    f_go, f_end = C.start(10) + 2, C.end(10) + 30
    for p_ in pris + [cart, hurt]:
        p_.keyframe_insert("location", frame=f_go)
        p_.location = p_.location + V((0, -6.5, 0))
        p_.keyframe_insert("location", frame=f_end)
    for i, p_ in enumerate(pris):
        Hm.pose(p_, "hands_up", f_go - 1)
        for k, f in enumerate(range(f_go, f_end, 10)):
            Hm.pose(p_, "walk_a" if (k + i) % 2 == 0 else "walk_b", f,
                    {"upper_arm.L": (-40, 0, 0), "forearm.L": (-40, 0, 0), "upper_arm.R": (-40, 0, 0), "forearm.R": (-40, 0, 0)})
        Hm.pose(p_, "stand", f_end + 4)
    # 무기를 메고 내려옴 (줄 앞 7명 소총)
    for i, p_ in enumerate(pris[:7]):
        m = lib.mat("PowRifle", (0.3, 0.18, 0.08))
        with at_origin(p_):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0.2, 0.15, 1.2))
            g = bpy.context.object
            g.name = f"PowRifle{i}"
            g.scale = (0.04, 0.05, 1.0)
            g.rotation_euler = (math.radians(20), 0, 0)
            g.data.materials.append(m)
            Hm._bone_attach(g, p_, "spine")
        M.hide_until(g, C.word(10, "무기") - 2)

    # ==== 명언 · 마지막 기사 ====
    f_motto = C.word(11, "칼")
    glow(sword_m, f_motto, 10.0, hold=40)
    jack.keyframe_insert("location", frame=C.start(11))
    jack.location = V((SX - 1.0, -2.5, 0.0))
    jack.keyframe_insert("location", frame=C.start(11) + 16)
    jack.rotation_euler.z = 0.0
    jack.keyframe_insert("rotation_euler", frame=C.start(11) + 16)
    Hm.pose(jack, "stand", C.start(11) + 4, SW)
    Hm.pose(jack, "stand", C.start(12) + 6, SW)
    for p_ in pris + [cart, hurt]:
        M.hide_from(p_, C.start(11) + 2)

    # ---- 카메라 ----
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=32)
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.collection.objects.link(aim)
    cam.constraints.clear()
    trc = cam.constraints.new("TRACK_TO")
    trc.target = aim
    trc.track_axis = "TRACK_NEGATIVE_Z"
    trc.up_axis = "UP_Y"
    fill = bpy.data.lights.new("CamFill", "AREA")  # 얼굴이 어둠에 묻히지 않게 카메라 쪽에서 약한 빛
    fill.energy = 60
    fill.size = 2.0
    fill.color = (1.0, 0.92, 0.82)
    fo = bpy.data.objects.new("CamFill", fill)
    bpy.context.collection.objects.link(fo)
    fo.parent = cam
    fo.location = (0.6, 0.4, 0.0)
    T = 15
    st = [
        (1, V((0.5, 0.9, 1.25)), V((0.0, 6.0, 1.55)), 32),                      # 0 예광탄 사이로 걸어오는 장교
        (C.start(1) + 3, V((1.1, -0.5, 1.55)), V((0.0, 2.4, 1.6)), 28),          # 1 무기 셋
        (C.start(2) + 3, V((0.45, 0.7, 1.65)), V((0.0, 2.4, 1.62)), 34),         # 2 미친 잭 얼굴
        (C.start(3) + 3, V((FX + 5.0, -7.5, 4.0)), V((FX + 2.0, 8.0, 0.6)), 30),  # 3 프랑스 담장·정찰대
        (C.start(4) + 3, V((FX + 0.6, 4.2, 1.8)), V((FX - 1.2, 0.4, 1.45)), 32),  # 4 활을 당김 (담장 너머 앞모습)
        (C.start(5) + 3, V((FX - 3.0, -6.0, 5.5)), V((FX + 2.0, 8.0, 0.4)), 28),  # 5 화살 궤적 전체
        (C.start(6) + 3, V((SX + 2.0, -18.0, 7.0)), V((SX, 8.0, 1.0)), 30),       # 6 살레르노 마을 밤
        (C.start(7) + 3, V((SX + 2.2, 9.0, 2.2)), V((SX - 1.0, 0.0, 1.0)), 30),  # 7 장검과 부하 (앞모습)
        (C.start(8) + 3, V((SX + 1.5, -2.5, 2.6)), V((SX + 0.0, 7.8, 1.0)), 30),   # 8 보초 하나씩
        (C.start(9) + 3, V((SX + 0.5, -2.5, 5.0)), V((SX, 11.5, 0.6)), 30),       # 9 포로 42명
        (C.start(10) + 3, V((SX + 2.5, -6.5, 2.2)), V((SX, 6.0, 1.0)), 30),       # 10 수레 끌고 내려옴
        (C.start(11) + 3, V((SX - 0.4, -5.2, 1.8)), V((SX - 1.0, -2.5, 1.65)), 30),  # 11 명언
        (C.start(12) + 3, V((SX - 0.6, -5.6, 0.8)), V((SX - 1.0, -2.5, 1.6)), 30),  # 12 마지막 기사(낮은 각도)
        (frames, V((SX - 0.4, -7.0, 0.9)), V((SX - 1.0, -2.5, 1.7)), 30),
    ]
    prev = None
    for k, (f, loc, tgt, lens) in enumerate(st):
        if prev is not None:
            hold_f = max(prev[0] + 1, f - T)
            if 1 <= k <= len(st) - 2:
                hold_f = max(prev[0] + 1, min(hold_f, C.end(k - 1)), f - 2 * T)
            _cam_station(cam, aim, hold_f, prev[1], prev[2], lens=prev[3])
        _cam_station(cam, aim, f, loc, tgt, lens=lens)
        prev = (f, loc, tgt, lens)

    bpy.context.scene["checks"] = json.dumps([
        [20, ["JackHead"]], [f_sw + 8, ["ClaymoreBlade", "JackHead"]], [f_bp + 4, ["Bagpipe"]],
        [C.word(2, "미친") + 4, ["JackHead"]], [f_near + 4, ["Patrol1Head"]], [C.start(5) + 8, ["ArrowPath"]],
        [C.word(5, "유일") + 6, ["OneShotRing"]], [C.end(7) - 6, ["JackHead", "CorporalHead"]],
        [caps[1] + 6, ["Sentry1Head"]], [f42 + 10, ["Pow3Head", "Pow36Head"]], [f_cart + 10, ["CartBed"]],
        [f_motto + 6, ["ClaymoreBlade", "JackHead"]], [C.start(12) + 20, ["JackHead"]]])
    return 1, frames


SHOTS8 = {"ep08_madjack": ep08_madjack}
