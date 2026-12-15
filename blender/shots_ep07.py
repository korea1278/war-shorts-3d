"""7편 오노다 히로오 — 루방섬 정글 한 장면(ep07_jungle). 1단위 = 1m.

초반 훅 (2026-12-15 사용자 지시 "초반 훅 신경 써서"):
  0~3초  화면 가득한 잎을 헤치고 총을 겨눈 병사 얼굴이 바로 눈앞에 (1945→1974 연도 카운터)
  3~6초  카메라가 위로 빠지며 끝없는 정글 한가운데 혼자인 모습 공개 ("아직도 총을 겨누고")
설명 원칙: 명령서(원인) → 전단(무시) → 동료 셋이 사라짐(혼자) → 주민 희생 30(수치) → 청년·상관·명령서(결과) → 총을 내려놓음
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
VILLAGE = V((15.0, 20.0, 0.0))


def jungle_ground():
    m = bpy.data.materials.new("JungleFloor")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.95
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.4
    n.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.09, 0.07, 0.04, 1)
    ramp.color_ramp.elements[1].color = (0.12, 0.2, 0.06, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.6
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "Ground"
    g.data.materials.append(m)
    return g


def leaf_proto():
    """넓은 열대 잎 (잎맥이 있는 길쭉한 잎 + 줄기)"""
    m = bpy.data.materials.new("Leaf")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.06, 0.22, 0.05, 1)
    p.inputs["Roughness"].default_value = 0.5
    sub = p.inputs.get("Subsurface Weight")
    if sub:
        sub.default_value = 0.15
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=1, location=(0, 0, 0))
    lf = bpy.context.object
    lf.scale = (0.22, 0.6, 0.02)
    lf.location = (0, 0.55, 0.45)
    lf.rotation_euler = (math.radians(-25), 0, 0)
    lf.data.materials.append(m)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    lf.name = "LeafProto"
    return lf, m


def tree(i, loc, h, rnd, bark, canopy):
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=rnd.uniform(0.22, 0.45), depth=h, location=(loc.x, loc.y, h / 2))
    t = bpy.context.object
    t.name = f"Trunk{i}"
    t.data.materials.append(bark)
    for k in range(3):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rnd.uniform(2.0, 3.2),
                                              location=(loc.x + rnd.uniform(-1.6, 1.6), loc.y + rnd.uniform(-1.6, 1.6),
                                                        h + rnd.uniform(-0.6, 1.0)))
        c = bpy.context.object
        c.scale.z = 0.6
        c.data.materials.append(canopy)
        bpy.ops.object.shade_smooth()


def hut(name, loc, rot):
    wood = lib.mat("HutWood", (0.3, 0.2, 0.11), rough=0.9)
    thatch = lib.mat("Thatch", (0.45, 0.36, 0.18), rough=0.95)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(loc.x, loc.y, 1.0))
    b = bpy.context.object
    b.scale = (2.6, 2.2, 2.0)
    b.rotation_euler.z = rot
    b.data.materials.append(wood)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=2.3, depth=1.6, location=(loc.x, loc.y, 2.8))
    r = bpy.context.object
    r.rotation_euler.z = rot + math.pi / 4
    r.scale = (1.15, 1.0, 1)
    r.data.materials.append(thatch)


def paper(name, loc, w=0.21, h=0.29, mat=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (w, h, 1)
    o.data.materials.append(mat or lib.mat("Paper", (0.92, 0.9, 0.84), rough=0.7))
    return o


def ep07_jungle(frames=1600, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep07-onoda", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(7)
    lib.world((0.18, 0.26, 0.2), 0.9)
    ground = jungle_ground()

    # ---- 정글: 큰 나무 + 덤불 잎 (가운데 빈터만 비움) ----
    bark = lib.mat("Bark", (0.18, 0.13, 0.08), rough=0.9)
    canopy = lib.mat("Canopy", (0.04, 0.16, 0.04), rough=0.8)
    k = 0
    for _ in range(140):
        x, y = rnd.uniform(-45, 45), rnd.uniform(-35, 55)
        near_cam8 = abs(x - (VILLAGE.x - 1)) < 4 and VILLAGE.y - 17 < y < VILLAGE.y - 3  # 마을 쪽 시야 길
        if math.hypot(x, y) < 7 or (VILLAGE - V((x, y, 0))).length < 9 or (abs(x) < 6 and -40 < y < -6) or near_cam8:
            continue
        tree(k, V((x, y, 0)), rnd.uniform(9, 16), rnd, bark, canopy)
        k += 1
    lf, leaf_m = leaf_proto()
    vg = ground.vertex_groups.new(name="bush")
    bpy.context.view_layer.objects.active = ground
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=80)
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in ground.data.vertices:
        d = math.hypot(v.co.x, v.co.y)
        dv = (VILLAGE.xy - v.co.xy).length
        w = 0.0 if d < 4.5 or dv < 7 else min(1.0, (d - 4.5) / 3.0)
        vg.add([v.index], w, "REPLACE")
    ps = ground.modifiers.new("bush", "PARTICLE_SYSTEM").particle_system
    st = ps.settings
    st.type = "HAIR"
    st.count = 9000
    st.hair_length = 1.0
    st.render_type = "OBJECT"
    st.instance_object = lf
    st.particle_size = 1.0
    st.size_random = 0.6
    st.use_rotation_instance = True
    st.use_advanced_hair = True
    st.rotation_mode = "NONE"
    st.use_rotations = True
    st.phase_factor_random = 2.0
    ps.vertex_group_density = "bush"
    ps.seed = 3
    lf.location = (0, 0, -30)

    # ---- 조명: 정글의 얼룩진 햇빛 → 결말 따뜻한 해질녘 ----
    sun = lib.sun(rot=(math.radians(35), math.radians(8), math.radians(-25)), energy=4.0, color=(1.0, 0.93, 0.78), angle=3)
    for f, (e, col) in [(1, (4.0, (1.0, 0.93, 0.78))), (C.start(12), (4.0, (1.0, 0.93, 0.78))),
                        (C.start(12) + 20, (5.0, (1.0, 0.72, 0.42))), (frames, (5.0, (1.0, 0.72, 0.42)))]:
        sun.data.energy = e
        sun.data.color = col
        sun.data.keyframe_insert("energy", frame=f)
        sun.data.keyframe_insert("color", frame=f)

    # ---- 오노다 (낡은 군복, 전투모, 소총) ----
    onoda = Hm.human("Onoda", "jp", loc=(0, 0, 0), rot_z=0.0, rifle=True, coat=False, skin=(0.78, 0.6, 0.45),
                     cloth=(0.33, 0.31, 0.19))

    # ==== 초반 훅 ====
    w74, w29 = C.word(0, "천구백칠십사"), C.word(0, "이십구")
    w_aim = C.word(1, "총을")
    # 훅 동안은 손의 소총 대신 카메라를 정면으로 겨눈 소총(개머리판·총열·노리쇠·가늠쇠)을 어깨에 둠
    steel = lib.mat("HookSteel", (0.1, 0.1, 0.11), rough=0.35, metal=0.8)
    wood = lib.mat("HookWood", (0.3, 0.17, 0.07), rough=0.6)
    hr = bpy.data.objects.new("HookRifle", None)
    bpy.context.collection.objects.link(hr)
    parts = []
    for (loc, sc_, m_) in [((0.13, 0.05, 1.40), (0.05, 0.42, 0.09), wood),     # 개머리판(어깨에 댐)
                           ((0.13, -0.38, 1.43), (0.045, 0.5, 0.06), wood),   # 총몸
                           ((0.13, -0.42, 1.475), (0.025, 0.14, 0.025), steel),  # 노리쇠
                           ((0.13, -0.66, 1.442), (0.02, 0.34, 0.02), steel)]:  # 총열
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        o = bpy.context.object
        o.scale = sc_
        o.data.materials.append(m_)
        parts.append(o)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.012, depth=0.2, location=(0.13, -0.92, 1.442),
                                        rotation=(math.radians(90), 0, 0))
    parts.append(bpy.context.object)
    parts[-1].data.materials.append(steel)
    for o in parts:
        o.parent = hr
    for n in Hm.rifle_parts(onoda):
        ob = bpy.data.objects[n]
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=1)
        ob.hide_render = False
        ob.keyframe_insert("hide_render", frame=C.start(2) - 6)
    M.hide_from(hr, C.start(2) - 6)
    Hm.pose(onoda, "aim", 1, {"upper_arm.L": (-75, 0, -10), "forearm.L": (-15, 0, 0), "upper_arm.R": (-60, 0, 25),
                               "forearm.R": (-60, 0, 0), "head": (6, 0, 0)})
    # 화면 가득한 잎 두 장이 좌우로 벌어지며 얼굴이 드러남
    hook_leaves = []
    for k_, sx in enumerate((-1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1, location=(0.25 * sx, -0.85, 1.55))
        h = bpy.context.object
        h.name = f"HookLeaf{k_}"
        h.scale = (0.32, 0.02, 0.75)
        h.rotation_euler = (0, math.radians(-20 * sx), 0)
        h.data.materials.append(leaf_m)
        h.keyframe_insert("location", frame=1)
        h.keyframe_insert("rotation_euler", frame=1)
        h.location = (0.95 * sx, -0.75, 1.5)
        h.rotation_euler = (0, math.radians(-55 * sx), math.radians(-35 * sx))
        h.keyframe_insert("location", frame=14)
        h.keyframe_insert("rotation_euler", frame=14)
        hook_leaves.append(h)
        M.hide_from(h, C.start(2))

    # ---- 명령서 (1944 '절대 항복하지 말 것') ----
    seal_m = M.emit_mat("Seal", (0.9, 0.1, 0.08), 0.0)
    order = paper("Order1944", (0.75, -0.25, 1.6), 0.26, 0.36)
    order.rotation_euler = (math.radians(80), 0, math.radians(-12))
    ink = lib.mat("Ink", (0.08, 0.07, 0.06), rough=0.6)
    for li in range(7):  # 세로 먹 글줄 (읽을 수 있는 글자는 없음) — 종이 기준 좌표로 붙임
        bpy.ops.mesh.primitive_cube_add(size=1)
        ln = bpy.context.object
        ln.data.materials.append(ink)
        ln.parent = order
        ln.location = (0.33 - li * 0.1, 0.06 * (li % 2), 0.003)
        ln.scale = (0.03, 0.72 - 0.08 * (li % 3), 0.002)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=1, depth=0.004)
    seal = bpy.context.object
    seal.data.materials.append(seal_m)
    seal.parent = order
    seal.location = (-0.33, -0.36, 0.004)
    seal.scale = (0.12, 0.09, 1)
    f_ord = C.word(3, "명령")
    M.pop_in(order, f_ord)
    ss = seal_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f, v in [(C.word(4, "절대") - 1, 0.0), (C.word(4, "절대") + 4, 12.0), (C.end(4), 4.0)]:
        ss.default_value = v
        ss.keyframe_insert("default_value", frame=f)
    M.hide_from(order, C.start(5))
    Hm.pose(onoda, "aim", C.start(2) - 6)
    Hm.pose(onoda, "stand", C.start(2) + 6)

    # ---- 전단 비 (1945) ----
    f_leaf = C.word(5, "전단")
    pm = lib.mat("Leaflet", (0.95, 0.93, 0.86), rough=0.7)
    leaflets = []
    for i in range(70):
        x, y = rnd.uniform(-3.5, 3.5), rnd.uniform(-3, 5)
        p = paper(f"Leaflet{i}", (x, y, 14 + rnd.uniform(0, 4)), 0.15, 0.21, pm)
        f0 = f_leaf - 10 + rnd.randint(0, 25)
        M.hide_until(p, f0)
        p.keyframe_insert("location", frame=f0)
        p.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
        p.keyframe_insert("rotation_euler", frame=f0)
        p.location = (x + rnd.uniform(-1, 1), y + rnd.uniform(-1, 1), 0.01)
        p.rotation_euler = (0, 0, rnd.uniform(0, 6))
        p.keyframe_insert("location", frame=f0 + 55)
        p.keyframe_insert("rotation_euler", frame=f0 + 55)
        leaflets.append(p)
    # 손에 든 전단 한 장 → '속임수'에서 떨어뜨림
    held = paper("HeldLeaflet", (0.0, -0.42, 1.1), 0.15, 0.21, pm)
    held.rotation_euler = (math.radians(70), 0, 0)
    f_trick = C.word(6, "속임수")
    M.hide_until(held, C.start(6))
    Hm.pose(onoda, "read", C.start(6))
    held.keyframe_insert("location", frame=f_trick + 4)
    held.keyframe_insert("rotation_euler", frame=f_trick + 4)
    held.location = (0.3, -0.7, 0.01)
    held.rotation_euler = (0, 0, 0.6)
    held.keyframe_insert("location", frame=f_trick + 22)
    held.keyframe_insert("rotation_euler", frame=f_trick + 22)
    Hm.pose(onoda, "read", f_trick + 2)
    Hm.pose(onoda, "stand", f_trick + 10)
    xm = M.emit_mat("FakeX", (1.0, 0.1, 0.08), 6.0)
    for a in (45, -45):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.3, -0.7, 0.03))
        b = bpy.context.object
        b.name = f"FakeX{a}"
        b.scale = (0.32, 0.025, 0.01)
        b.rotation_euler.z = math.radians(a)
        b.data.materials.append(xm)
        M.hide_until(b, f_trick + 20)
        M.hide_from(b, C.start(7))
    for p in leaflets + [held]:
        M.hide_from(p, C.start(8))

    # ---- 동료 셋: 하나둘 사라지고 혼자 ----
    mates = []
    for i, (x, y) in enumerate([(-1.6, 0.8), (1.5, 0.9), (-0.6, 1.9)]):
        m = Hm.human(f"Mate{i}", "jp", loc=(x, y, 0), rot_z=math.atan2(-x, -(-y)) * 0, rifle=True, coat=False,
                     cloth=(0.34, 0.32, 0.2), skin=(0.77 - 0.03 * i, 0.58, 0.44))
        Hm.pose(m, "stand", 1)
        M.hide_until(m, C.start(7))
        mates.append(m)
    goes = [C.word(7, "떠나"), C.word(7, "숨졌"), C.word(7, "숨졌") + 8]
    ghost = M.emit_mat("Gone", (0.6, 0.65, 0.7), 0.0)
    for m, f in zip(mates, goes):
        M.hide_from(m, f + 4)
    lone = M.emit_mat("LoneRing", (1.0, 0.82, 0.35), 4.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.7, minor_radius=0.02, location=(0, 0, 0.03))
    ring = bpy.context.object
    ring.name = "LoneRing"
    ring.data.materials.append(lone)
    M.pop_in(ring, C.word(7, "혼자"))
    M.hide_from(ring, C.start(8) + 2)

    # ---- 주민 희생 약 30명: 마을 옆 흰 돌 30개가 하나씩 ----
    for i, (dx, dy, r) in enumerate([(-4, 2, 0.3), (3, 3.5, 1.2), (0.5, -3.5, 2.4)]):
        hut(f"Hut{i}", VILLAGE + V((dx, dy, 0)), r)
    stone_m = lib.mat("Memorial", (0.85, 0.85, 0.82), rough=0.6)
    f30 = C.word(8, "삼십")
    stones = []
    for i in range(30):
        x = VILLAGE.x - 2.0 + (i % 6) * 0.8
        y = VILLAGE.y - 5.0 - (i // 6) * 0.8
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.18))
        s_ = bpy.context.object
        s_.name = f"Stone{i}"
        s_.scale = (0.22, 0.1, 0.36)
        s_.data.materials.append(stone_m)
        M.pop_in(s_, f30 - 10 + i)
        stones.append(s_)

    # ---- 1974: 일본 청년(배낭·텐트) ----
    suzuki = Hm.human("Suzuki", "civ", loc=(2.4, -2.6, 0), rot_z=math.atan2(-2.4, -2.6) + math.pi, coat=False,
                      cloth=(0.75, 0.55, 0.2), backpack=True, skin=(0.8, 0.62, 0.48))
    tent_m = lib.mat("Tent", (0.25, 0.4, 0.55), rough=0.8)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=1.1, depth=1.2, location=(3.6, -0.9, 0.6))
    tent = bpy.context.object
    tent.name = "Tent"
    tent.rotation_euler.z = math.pi / 4
    tent.data.materials.append(tent_m)
    f_find = C.word(9, "찾아")
    for o in (suzuki, tent):
        M.hide_until(o, C.start(9))
    Hm.pose(suzuki, "stand", C.start(9))
    Hm.pose(suzuki, "hands_up", f_find - 4)
    Hm.pose(suzuki, "hands_up", C.end(9))
    Hm.pose(suzuki, "stand", C.start(10) + 6)
    # 오노다는 청년 쪽으로 돌아 겨눔 → 다시 카메라 쪽
    onoda.keyframe_insert("rotation_euler", frame=C.start(9))
    onoda.rotation_euler.z = math.atan2(2.4, 2.6) * -1 + 0.0
    onoda.keyframe_insert("rotation_euler", frame=C.start(9) + 8)
    Hm.pose(onoda, "stand", C.start(9))
    Hm.pose(onoda, "aim", C.start(9) + 8)
    Hm.pose(onoda, "aim", C.end(9))
    Hm.pose(onoda, "stand", C.start(10) + 4)
    onoda.keyframe_insert("rotation_euler", frame=C.start(10))
    onoda.rotation_euler.z = 0.0
    onoda.keyframe_insert("rotation_euler", frame=C.start(10) + 8)

    # ---- 옛 상관: 명령서를 읽어 줌 ----
    tani = Hm.human("Taniguchi", "civ", loc=(-5, -6, 0), coat=True, cloth=(0.12, 0.12, 0.14), hair=(0.6, 0.6, 0.6),
                    skin=(0.76, 0.58, 0.46))
    M.hide_until(tani, C.start(11) - 30)
    Hm.walk(tani, (-5.0, -6.0, 0.0), (-0.9, -1.4, 0.0), C.start(11) - 30, C.start(11) + 14, step=9)
    face = V((0, 0, 0)) - V((-0.9, -1.4, 0))
    tani.rotation_euler.z = math.atan2(face.x, -face.y)
    tani.keyframe_insert("rotation_euler", frame=C.start(11) + 16)
    f_doc = C.word(11, "명령서")
    Hm.pose(tani, "read", f_doc - 8)
    doc_m = M.emit_mat("OrderGlow", (1.0, 0.9, 0.6), 0.0)
    doc = paper("Order1974", (-0.75, -1.0, 1.12), 0.21, 0.29, doc_m)
    doc.rotation_euler = (math.radians(70), 0, math.atan2(face.x, -face.y))
    M.hide_until(doc, f_doc - 6)
    ds = doc_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f, v in [(f_doc - 1, 0.0), (f_doc + 6, 6.0), (C.end(11) + 10, 2.0)]:
        ds.default_value = v
        ds.keyframe_insert("default_value", frame=f)

    # ---- 29년 만에 총을 내려놓음 ----
    f_down = C.word(12, "내려")
    for n in Hm.rifle_parts(onoda):
        M.hide_from(bpy.data.objects[n], f_down + 6)
    wood = lib.mat("GroundRifleWood", (0.32, 0.18, 0.08), rough=0.6)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.05, -0.38, 0.04))
    gr = bpy.context.object
    gr.name = "RifleDown"
    gr.scale = (1.15, 0.06, 0.05)
    gr.rotation_euler.z = math.radians(12)
    gr.data.materials.append(wood)
    M.hide_until(gr, f_down + 6)
    Hm.pose(onoda, "stand", f_down - 8)
    Hm.pose(onoda, "carry", f_down)  # 두 손으로 총을 내려놓는 동작
    Hm.pose(onoda, "stand", f_down + 14)

    # ---- 카메라 ----
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=32)
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.collection.objects.link(aim)
    cam.constraints.clear()
    trc = cam.constraints.new("TRACK_TO")
    trc.target = aim
    trc.track_axis = "TRACK_NEGATIVE_Z"
    trc.up_axis = "UP_Y"
    T = 15
    st = [
        (1, V((0.5, -1.5, 1.5)), V((0.05, 0.0, 1.45)), 32),            # 0 잎 너머 총구·얼굴
        (C.start(1) + 3, V((0.0, -2.3, 1.75)), V((0.0, 0.0, 1.35)), 32),  # 1 얼굴 → 위로 빠짐
        (C.start(2) + 3, V((0.6, -3.4, 1.75)), V((0.0, 0.0, 1.3)), 32),   # 2 이름
        (C.start(3) + 3, V((1.1, -2.9, 1.7)), V((0.4, -0.2, 1.45)), 32),   # 3 명령서
        (C.start(4) + 3, V((1.0, -2.3, 1.7)), V((0.6, -0.25, 1.55)), 34),  # 4 항복 금지
        (C.start(5) + 3, V((1.5, -7.5, 2.0)), V((0.0, 0.0, 3.0)), 28),    # 5 전단 비
        (C.start(6) + 3, V((0.7, -2.9, 1.45)), V((0.1, -0.5, 0.75)), 32),   # 6 속임수
        (C.start(7) + 3, V((0.0, -6.5, 2.6)), V((0.0, 0.8, 0.9)), 30),    # 7 동료 셋
        (C.start(8) + 3, VILLAGE + V((-1.5, -19.0, 9.0)), VILLAGE + V((0.0, -5.5, -1.5)), 30),  # 8 주민 30
        (C.start(9) + 3, V((2.6, -7.0, 2.2)), V((1.0, -1.2, 1.0)), 30),   # 9 청년
        (C.start(10) + 3, V((0.5, -2.6, 1.65)), V((0.0, 0.0, 1.45)), 34),  # 10 명령 없이는
        (C.start(11) + 3, V((3.0, -5.5, 2.1)), V((-0.5, -0.8, 1.2)), 30),  # 11 옛 상관·명령서
        (C.start(12) + 3, V((0.6, -2.5, 2.7)), V((0.0, -0.3, 0.2)), 32),  # 12 총을 내려놓음
        (C.start(13) + 3, V((0.0, -26.0, 34.0)), V((0.0, 2.0, 0.0)), 30),  # 13 끝없는 정글
        (frames, V((0.0, -30.0, 40.0)), V((0.0, 3.0, 0.0)), 30),
    ]
    # 1번 문장: 얼굴 앞에서 위로 크게 빠지며 정글 공개 (문장 끝에 도착)
    st.insert(2, (w_aim + 4, V((3.0, -14.0, 9.0)), V((0.0, 0.0, 1.2)), 30))
    prev = None
    for k, (f, loc, tgt, lens) in enumerate(st):
        if prev is not None:
            hold_f = max(prev[0] + 1, f - T)
            if k == 2:  # 정글 공개: 문장 시작 후 천천히 끝까지 빠짐
                hold_f = prev[0] + 2
            _cam_station(cam, aim, hold_f, prev[1], prev[2], lens=prev[3])
        _cam_station(cam, aim, f, loc, tgt, lens=lens)
        prev = (f, loc, tgt, lens)

    bpy.context.scene["checks"] = json.dumps([
        [20, ["OnodaHead"]], [w_aim + 4, ["Onoda"]], [C.word(2, "오노다") + 6, ["OnodaHead"]],
        [C.word(4, "절대") + 6, ["Order1944"]], [f_leaf + 30, ["Leaflet10"]], [f_trick + 24, ["HeldLeaflet"]],
        [C.word(7, "떠나") - 2, ["Mate0", "Mate1"]], [f30 + 25, ["Stone28"]], [f_find + 4, ["SuzukiHead", "OnodaHead"]],
        [C.end(10) - 4, ["OnodaHead"]], [f_doc + 8, ["Order1974", "TaniguchiHead"]], [f_down + 10, ["RifleDown"]]])
    return 1, frames


SHOTS7 = {"ep07_jungle": ep07_jungle}
