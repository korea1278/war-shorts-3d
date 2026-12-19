"""11편 '민스미트 작전' (1943) — 화면 표준 v2: 카메라 여러 대(컷) + 클로즈업. 1단위 = 1m (지도는 경위도 1도 = 6).

구역: S(원점) 새벽 우엘바 앞바다(어선·떠 있는 장교·사슬 가방) · U(x=-70) 밤바다 잠수함 · T(x=100) 사무실 책상(편지)
      G(x=-400) 지중해 지도 · P(x=300) 주머니 소지품 · L(x=400) 시칠리아 상륙 해변 · R(x=500) 우엘바 묘지 묘비
시신은 엎드린 채 떠 있음(얼굴 안 보임) — 끔찍하지 않게, 노란 구명조끼·검은 가방·사슬로 알아보게 함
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
from shots_ep03 import Cues
from shots_ep08 import at_origin
from shots_ep09 import Cutter, box, empty, key, tex_mat
from shots_ep10 import curve_line, text_obj

V = Vector
UX, TX, GX, PX, LX, RX = -70.0, 160.0, -400.0, 260.0, 360.0, 500.0
S = 6.0  # 지도: 경위도 1도


def ll(lon, lat, z=0.0):
    return V((GX + (lon - 9.0) * S, (lat - 39.0) * S, z))


def land(name, pts, mat_, z=0.0, h=0.4):
    """경위도 다각형 → 두께 있는 땅 조각"""
    me = bpy.data.meshes.new(name)
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0:  # 반시계 방향으로 (면이 위를 보게)
        pts = pts[::-1]
    vs = [ll(a, b, z) for a, b in pts]
    me.from_pydata([tuple(v) for v in vs], [], [list(range(len(vs)))])
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat_)
    so = o.modifiers.new("t", "SOLIDIFY")
    so.thickness = h
    so.offset = 1.0
    return o


def map_arrow(name, a, b, mat_, bend=3.0, width=0.5, z=0.8):
    """지도 위 화살표(곡선 + 머리)"""
    pa, pb = ll(*a, z), ll(*b, z)
    mid = (pa + pb) / 2 + (pb - pa).cross(V((0, 0, 1))).normalized() * bend
    pts = []
    for i in range(24):
        t = i / 23
        p = (1 - t) ** 2 * pa + 2 * (1 - t) * t * mid + t * t * pb
        pts.append((p.x, p.y))
    cu = curve_line(name, pts, mat_, width, z)
    d = (pb - V(pts[-3] + (z,))).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=width * 3, depth=width * 5, location=pb)
    head = bpy.context.object
    head.name = name + "Head"
    head.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    head.data.materials.append(mat_)
    return cu, head


def briefcase(name, loc, leather, brass):
    root = empty(name, loc)
    for nm, c, s in [("Body", (0, 0, 0), (0.44, 0.13, 0.32)), ("Flap", (0, -0.066, 0.06), (0.44, 0.01, 0.2))]:
        o = box(name + nm, c, s, leather)
        o.parent = root
    for x in (-0.12, 0.12):
        o = box(f"{name}Clasp{x}", (x, -0.075, 0.08), (0.04, 0.012, 0.05), brass)
        o.parent = root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.06, minor_radius=0.012, location=(0, 0, 0.19))
    h = bpy.context.object
    h.name = name + "Handle"
    h.rotation_euler.x = math.pi / 2
    h.scale.y = 0.6
    h.data.materials.append(leather)
    h.parent = root
    return root


def chain(name, a, b, steel, n=14):
    """a → b 사이 사슬 고리 (번갈아 90도)"""
    links = []
    d = b - a
    rot = d.to_track_quat("Y", "Z").to_euler()
    for i in range(n):
        p = a + d * (i + 0.5) / n
        bpy.ops.mesh.primitive_torus_add(major_radius=d.length / n * 0.62, minor_radius=0.007, location=p)
        o = bpy.context.object
        o.name = f"{name}{i}"
        o.scale.x = 0.55
        o.rotation_euler = rot
        o.rotation_euler.rotate_axis("Y", (i % 2) * math.pi / 2)
        o.data.materials.append(steel)
        links.append(o)
    return links


def letter(name, loc, paper, ink, rot_z=0.0, lines=9, words=None, red=None):
    """편지지 한 장 (먹 글줄 + 필요하면 큰 단어와 붉은 밑줄)"""
    root = empty(name, loc)
    root.rotation_euler.z = rot_z
    pg = box(name + "Page", (0, 0, 0.001), (0.21, 0.29, 0.002), paper)
    pg.parent = root
    rnd = random.Random(hash(name) % 1000)
    for i in range(lines):
        w = rnd.uniform(0.11, 0.17)
        ln = box(f"{name}L{i}", (-0.085 + w / 2, 0.11 - i * 0.022, 0.0025), (w, 0.004, 0.001), ink)
        ln.parent = root
    out = {}
    for k, (txt, y) in enumerate(words or []):
        t = text_obj(f"{name}W{k}", txt, (0, y, 0.003), 0.03, ink, rot=(0, 0, 0))
        t.parent = root
        out[txt] = t
        if red:
            u = box(f"{name}U{k}", (0, y - 0.019, 0.0032), (0.001, 0.004, 0.001), red)
            u.parent = root
            out[txt + "_u"] = u
    return root, out


def ep11_mincemeat(frames=1900, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep11-mincemeat", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(11)
    sc = bpy.context.scene
    sc["own_lights"] = 1
    sc["sat"], sc["light"], sc["agx_look"], sc["exposure"] = 1.3, 1.0, "AgX - Punchy", 0.0
    lib.world((0.5, 0.55, 0.65), 1.0)
    import look_v2
    sc["own_sky"] = 1
    look_v2._sky(sc.world, top=(0.18, 0.3, 0.6), horizon=(0.95, 0.66, 0.5), strength=0.9)  # 새벽: 아래는 주황, 위는 파랑
    bgs = sc.world.node_tree.nodes["Background"].inputs[1]

    # ---- 해: 새벽(주황 낮은 해) · 7문장 밤(푸른 달빛) · 10문장 한낮 · 11~ 노을 ----
    sun = lib.sun(rot=(math.radians(80), 0, math.radians(-150)), energy=3.0, color=(1.0, 0.6, 0.32), angle=2)
    for f, e, col in [(1, 3.0, (1.0, 0.6, 0.32)), (C.start(7) - 1, 3.0, (1.0, 0.6, 0.32)), (C.start(7), 0.35, (0.5, 0.6, 1.0)),
                      (C.start(8) - 1, 0.35, (0.5, 0.6, 1.0)), (C.start(8), 3.0, (1.0, 0.85, 0.7)),
                      (C.start(11) - 1, 3.0, (1.0, 0.85, 0.7)), (C.start(11), 2.6, (1.0, 0.55, 0.3))]:
        sun.data.energy = e
        sun.data.color = col
        sun.data.keyframe_insert("energy", frame=f)
        sun.data.keyframe_insert("color", frame=f)

    leather = lib.mat("Leather", (0.04, 0.03, 0.025), rough=0.35)
    brass = lib.mat("Brass", (0.8, 0.58, 0.2), rough=0.25, metal=0.9)
    steel = lib.mat("Steel", (0.55, 0.56, 0.58), rough=0.25, metal=1.0)
    paper = lib.mat("Paper", (0.92, 0.9, 0.84), rough=0.8)
    ink = lib.mat("Ink", (0.04, 0.04, 0.06), rough=0.6)
    red = M.emit_mat("RedInk", (0.9, 0.05, 0.04), 1.5)
    khaki = (0.36, 0.31, 0.18)

    # ==== S: 새벽 바다 — 떠 있는 장교 · 사슬로 묶인 가방 · 어선과 어부 ====
    sea = lib.ocean(size=320, wave=0.5, choppy=0.8, frames=frames, color=(0.02, 0.07, 0.12), res=10, spatial=40)
    sea.location = (-200, -150, 0)  # 오션 모디파이어는 물체 위치에서 +x·+y 쪽으로 펼쳐짐
    sp_ = sea.data.materials[0].node_tree.nodes["Principled BSDF"]  # 하늘빛을 덜 비추는 짙은 파란 바다 (모래처럼 보이지 않게)
    sp_.inputs["Base Color"].default_value = (0.01, 0.1, 0.18, 1)
    sp_.inputs["Roughness"].default_value = 0.28
    sp_.inputs["Specular IOR Level"].default_value = 0.25
    sea["nobevel"] = 1
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 120, -0.6))
    beach = bpy.context.object
    beach.scale = (300, 60, 1)
    beach.rotation_euler.x = math.radians(3)
    beach.data.materials.append(tex_mat("Sand", (0.55, 0.45, 0.3), (0.7, 0.6, 0.42), scale=2, bump=0.2))
    for k in range(14):  # 먼 해안의 하얀 집들 (우엘바)
        box(f"House{k}", (-60 + k * 9 + rnd.uniform(-2, 2), 150 + rnd.uniform(0, 10), 3), (6, 6, rnd.uniform(4, 9)),
            lib.mat(f"HouseW{k}", (0.85, 0.82, 0.75), rough=0.8))
    body = Hm.human("Martin", "civ", loc=(0, 0, 0), coat=True, cloth=khaki, skin=(0.62, 0.55, 0.5))
    vest_m = lib.mat("MaeWest", (0.95, 0.72, 0.05), rough=0.6)
    with at_origin(body):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.075, location=(0, 0, 1.32))
        vest = bpy.context.object
        vest.name = "MaeWest"
        vest.scale = (1.05, 0.85, 1.0)
        vest.data.materials.append(vest_m)
        Hm._bone_attach(vest, body, "spine")
    Hm.pose(body, "hands_up", 1, {"head": (20, 0, 0)})
    body.rotation_euler = (math.radians(-86), 0, math.radians(20))
    body.location = (0, 0, -0.06)  # 반쯤 잠김
    bpy.context.view_layer.update()
    sc.frame_set(1)
    hand = body.matrix_world @ body.pose.bones["hand.L"].head
    case = briefcase("Case", hand + V((0.55, -0.35, 0.02)), leather, brass)
    case.rotation_euler = (math.radians(80), math.radians(8), math.radians(25))
    chain(f"Chain", hand + V((0.02, -0.02, 0.02)), case.location + V((-0.12, 0.05, 0.12)), steel)
    # 어선 + 어부 (카메라 쪽을 봄)
    hullm = lib.mat("BoatHull", (0.12, 0.3, 0.5), rough=0.6)
    boat = empty("Boat", (3.4, 4.2, 0))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 0.1))
    hb = bpy.context.object
    hb.name = "BoatHull"
    hb.scale = (1.1, 3.0, 0.55)
    hb.data.materials.append(hullm)
    hb.parent = boat
    bm = box("BoatRim", (0, 0, 0.6), (2.0, 5.2, 0.12), lib.mat("BoatRim", (0.75, 0.15, 0.08), rough=0.6))
    bm.parent = boat
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.06, depth=3.2, location=(0, 0.8, 2.1))
    mast = bpy.context.object
    mast.data.materials.append(lib.mat("Mast", (0.4, 0.28, 0.15)))
    mast.parent = boat
    fisher = Hm.human("Fisher", "civ", loc=(3.0, 2.6, 0.62), rot_z=math.radians(20), coat=False,
                      cloth=(0.75, 0.72, 0.62), skin=(0.72, 0.5, 0.36))
    f_off = C.word(0, "장교가")
    Hm.pose(fisher, "stand", 1)
    Hm.pose(fisher, "hand_out", f_off)
    Hm.pose(fisher, "hand_out", C.end(1))

    # ==== U: 밤바다 — 떠오르는 잠수함과 갑판 위 강철 통 ====
    sub_m = lib.mat("SubHull", (0.08, 0.09, 0.1), rough=0.5, metal=0.3)
    sub = empty("Sub", (UX, 0, -3.0))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=(0, 0, 0))
    hull = bpy.context.object
    hull.name = "SubHull"
    hull.scale = (2.0, 30, 1.6)
    hull.data.materials.append(sub_m)
    hull.parent = sub
    tw = box("SubTower", (0, 2, 2.2), (1.5, 5, 2.8), sub_m)
    tw.parent = sub
    dk = box("SubDeck", (0, 0, 1.45), (2.2, 40, 0.15), lib.mat("SubDeck", (0.18, 0.17, 0.15), rough=0.8))
    dk.parent = sub
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.35, depth=2.1, location=(0.3, -6, 1.85))
    can = bpy.context.object
    can.name = "Canister"
    can.rotation_euler.x = math.pi / 2
    can.data.materials.append(steel)
    can.parent = sub
    f7 = C.start(7)
    key(sub, "location", [(f7 - 1, V((UX, 0, -3.0))), (f7 + 30, V((UX, 0, -0.3)))])
    for f, v in [(f7 - 1, 0.9), (f7, 0.06), (C.start(8) - 1, 0.06), (C.start(8), 0.9)]:  # 잠수함 장면만 밤하늘
        bgs.default_value = v
        bgs.keyframe_insert("default_value", frame=f)
    sailors = []
    for k, (x, y) in enumerate([(-0.6, -4.8), (0.9, -5.2), (-0.2, -7.6)]):
        s_ = Hm.human(f"Sailor{k}", "civ", loc=(UX + x, y, -0.3 + 1.53), coat=False, cloth=(0.07, 0.08, 0.14), lod=1)
        Hm.pose(s_, "stand", 1)
        M.hide_until(s_, f7 + 30)
        M.hide_from(s_, C.start(8))
        sailors.append(s_)
    moonl = lib.area((UX + 8, -20, 14), (0, 0, 0), energy=0, size=10, color=(0.55, 0.65, 1.0))
    moonl.data.energy = 0
    moonl.rotation_euler = (V((UX, -5, 1)) - moonl.location).to_track_quat("-Z", "Y").to_euler()
    for f, e in [(f7 - 1, 0), (f7, 9000), (C.start(8), 0)]:
        moonl.data.energy = e
        moonl.data.keyframe_insert("energy", frame=f)

    # ==== T: 사무실 책상 — 열린 가방과 편지, 건네는 스페인 장교와 독일 정보원 ====
    desk = tex_mat("Desk", (0.2, 0.1, 0.05), (0.35, 0.2, 0.1), scale=5.0, bump=0.2, axis="X")
    box("DeskTop", (TX, 0, 0.75), (1.8, 1.0, 0.06), desk)
    box("OfficeWall", (TX, 1.6, 1.6), (6, 0.2, 3.2), lib.mat("OfficeWall", (0.55, 0.62, 0.68), rough=0.9))
    box("OfficeFloor", (TX, 0, -0.02), (8, 8, 0.04), lib.mat("OfficeFloor", (0.3, 0.22, 0.15), rough=0.7))
    oc = briefcase("OpenCase", (TX - 0.5, 0.05, 0.94), leather, brass)
    oc.rotation_euler.x = math.radians(90)
    let1, w1 = letter("Letter1", (TX + 0.05, -0.12, 0.781), paper, ink, rot_z=0.08, lines=5,
                      words=[("GREECE", -0.03), ("SARDINIA", -0.085)], red=red)
    let2, _ = letter("Letter2", (TX + 0.32, 0.12, 0.78), paper, ink, rot_z=-0.15)
    for k in (0, 1):  # 붉은 밑줄이 하나씩 그어짐
        u = w1[["GREECE", "SARDINIA"][k] + "_u"]
        f_u = C.word(3, ["그리스와", "사르데냐에"][k])
        M.hide_until(u, f_u)
        key(u, "scale", [(f_u, V((0.001, 0.004, 0.001))), (f_u + 8, V((0.15, 0.004, 0.001)))])
    office_l = lib.area((TX - 1.2, -2.0, 3.0), (0, 0, 0), energy=0, size=2.5, color=(1.0, 0.9, 0.75))
    office_l.data.energy = 900
    office_l.rotation_euler = (V((TX, 0, 0.9)) - office_l.location).to_track_quat("-Z", "Y").to_euler()
    spa = Hm.human("Spanish", "drv", loc=(TX - 0.55, 0.55, 0), coat=True, cloth=(0.1, 0.12, 0.2), skin=(0.75, 0.55, 0.42))
    ger = Hm.human("German", "civ", loc=(TX + 0.55, 0.55, 0), coat=True, cloth=(0.22, 0.22, 0.24), skin=(0.85, 0.66, 0.55))
    f4 = C.start(4)
    f_give = C.word(4, "넘겼고")
    for a_, ps in [(spa, "hand_out"), (ger, "hand_out")]:
        Hm.pose(a_, "stand", 1)
    Hm.pose(spa, "stand", f4 + 2)
    Hm.pose(spa, "hand_out", f4 + 12)
    Hm.pose(ger, "stand", f_give - 8)
    Hm.pose(ger, "hand_out", f_give)
    handed, _ = letter("Handed", (TX - 0.25, 0.1, 1.15), paper, ink, lines=7)
    handed.rotation_euler = (math.radians(70), 0, 0)
    key(handed, "location", [(f4 + 12, V((TX - 0.22, 0.12, 1.12))), (f_give + 4, V((TX + 0.22, 0.12, 1.12)))])
    M.hide_until(handed, f4)
    M.hide_from(handed, C.start(5))
    # 6문장 '전부 가짜' — 편지 위에 붉은 X
    xs = []
    for k, ang in enumerate((40, -40)):
        x_ = box(f"FakeX{k}", (TX + 0.05, -0.12, 0.79), (0.36, 0.025, 0.004), red)
        x_.rotation_euler.z = math.radians(ang) + 0.08
        f_x = C.word(6, "가짜였습니다") + k * 4
        M.hide_until(x_, f_x)
        key(x_, "scale", [(f_x, V((0.001, 0.025, 0.004))), (f_x + 6, V((0.36, 0.025, 0.004)))])
        xs.append(x_)

    # ==== G: 지중해 지도 ====
    sea_m = lib.mat("MapSea", (0.16, 0.36, 0.55), rough=0.6)
    land_m = tex_mat("MapLand", (0.62, 0.56, 0.42), (0.72, 0.66, 0.5), scale=0.05, bump=0.1)
    box("MapSea", (GX + 30, 0, -0.1), (260, 140, 0.2), sea_m)
    LANDS = {
        "Iberia": [(-9.5, 43.5), (-1.8, 43.4), (3.2, 42.3), (0.2, 39.5), (-0.6, 37.6), (-2, 36.7), (-5.5, 36), (-7.4, 37.2),
                   (-8.9, 37), (-9.5, 39), (-8.8, 41.8)],
        "France": [(-1.8, 43.4), (3.2, 42.4), (4, 43.4), (6, 43.1), (7.5, 43.8), (7, 46.5), (-1.8, 46.5)],
        "Italy": [(7.5, 43.8), (8.8, 44.4), (10.2, 43.9), (10.5, 43.0), (11.2, 42.4), (12.6, 41.5), (14.0, 40.8), (14.8, 40.2),
                  (15.7, 39.4), (15.6, 38.0), (16.1, 38.0), (16.6, 38.8), (17.2, 39.4), (18.5, 40.1), (17.5, 40.8), (16.0, 41.4),
                  (14.5, 42.2), (13.6, 43.5), (12.4, 44.2), (13.7, 45.6), (13.7, 46.5), (7, 46.5)],
        "Balkans": [(13.7, 45.6), (15, 45.3), (17.5, 43.0), (19.5, 42.0), (19.5, 40.5), (20, 39.7), (21, 40.8), (23, 41),
                    (26, 41), (28, 42), (28, 46.5), (13.7, 46.5)],
        "Greece": [(20, 39.7), (20.8, 39.1), (21.3, 38.4), (21.1, 37.9), (21.7, 36.8), (22.5, 36.4), (22.9, 37.4), (23.8, 38.0),
                   (22.9, 38.3), (23.4, 39.2), (24, 40.1), (26, 41), (23, 41), (21, 40.8)],
        "Sicily": [(12.4, 38.1), (13.4, 38.2), (15.6, 38.3), (15.1, 37.3), (15.1, 36.7), (14.3, 37.0), (12.5, 37.6)],
        "Sardinia": [(8.2, 41.1), (9.5, 41.2), (9.8, 40.5), (9.6, 39.2), (9.0, 39.0), (8.4, 38.9), (8.4, 39.9)],
        "Corsica": [(8.6, 42.9), (9.4, 43.0), (9.5, 42.0), (9.2, 41.4), (8.7, 41.7)],
        "Africa": [(-9, 35.8), (-5.9, 35.8), (-2, 35.1), (3, 36.8), (10, 37.3), (11, 36.9), (10.2, 34.5), (11.5, 33.1), (15, 32.3),
                   (20, 31), (25, 31.6), (30, 31.2), (30, 28), (-9, 28)],
    }
    lands = {k: land("Land" + k, v, land_m) for k, v in LANDS.items()}
    hi_m = {k: M.emit_mat(f"Hi{k}", c, 0.0) for k, c in (("Sardinia", (0.9, 0.15, 0.1)), ("Greece", (0.9, 0.15, 0.1)),
                                                        ("Sicily", (1.0, 0.75, 0.15)))}
    for k, m_ in hi_m.items():
        lands[k].data.materials[0] = m_
        pb = m_.node_tree.nodes["Principled BSDF"]
        pb.inputs["Base Color"].default_value = (0.62, 0.56, 0.42, 1)
    huelva, _ = M.pin(ll(-6.95, 37.25), 2.0, (1.0, 0.95, 0.9), "HuelvaPin", radius=0.9, glow=3.0)
    plan_m = M.emit_mat("PlanArrow", (0.95, 0.95, 0.95), 2.0)
    pa1 = map_arrow("PlanGreece", (15, 32.6), (22, 37.0), plan_m, bend=-6)
    pa2 = map_arrow("PlanSardinia", (9.5, 37.0), (9.0, 38.8), plan_m, bend=2)
    f3 = C.start(3)
    for (cu, head), w_ in ((pa1, "그리스와"), (pa2, "사르데냐에")):
        f_ = C.word(3, w_)
        M.draw_on(cu, f_, f_ + 16)
        M.hide_until(head, f_ + 16)
    for k, w_ in (("Greece", "그리스와"), ("Sardinia", "사르데냐에")):
        M.fade(lands[k], hi_m[k], C.word(3, w_), 1.2, 8)
        pb = hi_m[k].node_tree.nodes["Principled BSDF"]
        pb.inputs["Base Color"].keyframe_insert("default_value", frame=C.word(3, w_))
        pb.inputs["Base Color"].default_value = (0.85, 0.2, 0.12, 1)
        pb.inputs["Base Color"].keyframe_insert("default_value", frame=C.word(3, w_) + 8)
    # 5문장: 독일군 부대(검은 덩어리)가 사르데냐·그리스로
    unit_m = lib.mat("GerUnit", (0.08, 0.08, 0.09), rough=0.5)
    f5 = C.start(5)
    units = []
    for k, (a, b) in enumerate([((11.5, 44.5), (9.1, 40.2)), ((10.8, 43.2), (9.0, 39.6)), ((20.5, 44.5), (22.0, 38.6)),
                                ((22.5, 44.0), (23.2, 39.6)), ((18.5, 44.5), (21.4, 39.6))]):
        u = box(f"GerUnit{k}", ll(*a, 0.9), (2.2, 1.4, 1.2), unit_m)
        key(u, "location", [(f5 + k * 4, ll(*a, 0.9)), (f5 + 40 + k * 4, ll(*b, 0.9))])
        M.hide_until(u, f5 - 2)
        units.append(u)
    # 9·10문장: 진짜 목표 시칠리아 (금빛) + 상륙 화살표
    f9 = C.start(9)
    M.fade(lands["Sicily"], hi_m["Sicily"], C.word(9, "시칠리아"), 3.0, 8)
    pbs = hi_m["Sicily"].node_tree.nodes["Principled BSDF"]
    pbs.inputs["Base Color"].keyframe_insert("default_value", frame=C.word(9, "시칠리아"))
    pbs.inputs["Base Color"].default_value = (1.0, 0.75, 0.15, 1)
    pbs.inputs["Base Color"].keyframe_insert("default_value", frame=C.word(9, "시칠리아") + 8)
    gold_m = M.emit_mat("LandingGold", (1.0, 0.78, 0.15), 5.0)
    la1 = map_arrow("LandSicily1", (11.0, 34.0), (14.6, 36.9), gold_m, bend=-2)
    la2 = map_arrow("LandSicily2", (13.5, 33.5), (15.0, 36.8), gold_m, bend=1)
    for cu, head in (la1, la2):
        M.draw_on(cu, f9 + 6, f9 + 26)
        M.hide_until(head, f9 + 26)
    map_l = lib.area((GX + 30, -10, 120), (0, 0, 0), energy=0, size=160, color=(1.0, 0.97, 0.9))
    map_l.data.energy = 220000

    # ==== P: 주머니 소지품 (약혼녀 사진 · 극장표 · 편지 · 신분증 · 열쇠) ====
    box("PTable", (PX, 0, -0.02), (1.2, 1.0, 0.04), tex_mat("PTable", (0.12, 0.08, 0.05), (0.22, 0.14, 0.08), scale=6, axis="X"))
    box("Wallet", (PX - 0.2, 0.08, 0.006), (0.2, 0.12, 0.012), leather)
    photo = box("Photo", (PX + 0.02, 0.1, 0.006), (0.09, 0.12, 0.003), lib.mat("PhotoPaper", (0.92, 0.88, 0.8), rough=0.5))
    photo.rotation_euler.z = 0.12
    sepia = lib.mat("Sepia", (0.45, 0.32, 0.2), rough=0.6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.016, location=(PX + 0.019, 0.112, 0.009))
    hd = bpy.context.object
    hd.scale.z = 0.2
    hd.data.materials.append(sepia)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, location=(PX + 0.022, 0.08, 0.008))
    sh = bpy.context.object
    sh.scale = (1.0, 0.6, 0.15)
    sh.data.materials.append(sepia)
    tick_m = lib.mat("Ticket", (0.95, 0.55, 0.45), rough=0.6)
    for k in range(2):
        t_ = box(f"Ticket{k}", (PX + 0.2 + k * 0.03, -0.1 + k * 0.05, 0.004 + k * 0.002), (0.12, 0.05, 0.002), tick_m)
        t_.rotation_euler.z = -0.3 + k * 0.25
        tt = text_obj(f"TicketText{k}", "THEATRE", (PX + 0.2 + k * 0.03, -0.1 + k * 0.05, 0.007 + k * 0.002), 0.017, ink,
                      rot=(0, 0, -0.3 + k * 0.25))
    let3, _ = letter("LoveLetter", (PX - 0.18, -0.15, 0.002), paper, ink, rot_z=0.35, lines=11)
    box("IDCard", (PX + 0.25, 0.18, 0.004), (0.1, 0.07, 0.003), lib.mat("IDCard", (0.75, 0.7, 0.55), rough=0.6))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.02, minor_radius=0.003, location=(PX + 0.06, -0.24, 0.003))
    bpy.context.object.data.materials.append(brass)
    p_l = lib.area((PX - 0.4, -0.8, 1.2), (0, 0, 0), energy=0, size=1.0, color=(1.0, 0.9, 0.75))
    p_l.data.energy = 120
    p_l.rotation_euler = (V((PX, 0, 0)) - p_l.location).to_track_quat("-Z", "Y").to_euler()

    # ==== L: 시칠리아 해변 — 다가오는 상륙정 (앞판이 카메라 쪽) ====
    water = lib.mat("LandWater", (0.05, 0.25, 0.35), rough=0.15)
    box("LWater", (LX, 120, -0.05), (120, 240, 0.1), water)
    box("LSand", (LX, -30, 0.0), (120, 60, 0.3), tex_mat("LSand", (0.7, 0.6, 0.42), (0.8, 0.7, 0.5), scale=1.5, bump=0.2))
    lcm = lib.mat("LCVP", (0.32, 0.36, 0.3), rough=0.7)
    f10 = C.start(10)
    for k in range(7):
        x = LX - 18 + k * 6 + rnd.uniform(-1, 1)
        y0 = 42 + rnd.uniform(0, 14)
        craft = empty(f"Craft{k}", (x, y0, 0))
        b_ = box(f"CraftHull{k}", (0, 0, 0.6), (3.2, 10, 1.6), lcm)
        b_.parent = craft
        r_ = box(f"CraftRamp{k}", (0, -5.0, 0.75), (3.2, 0.15, 1.7), lcm)
        r_.parent = craft
        for j in range(4):  # 철모 쓴 병사 머리
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.18, location=(-1.0 + j * 0.65, -3.5, 1.55))
            hm = bpy.context.object
            hm.scale.z = 0.6
            hm.data.materials.append(lib.mat(f"Helm{k}{j}", (0.25, 0.28, 0.2), rough=0.6))
            hm.parent = craft
        key(craft, "location", [(f10 - 10, V((x, y0, 0))), (C.end(10) + 10, V((x, y0 - 30, 0)))], "LINEAR")

    # ==== R: 우엘바 묘지 — 하얀 묘비 (글린도어 마이클 / 윌리엄 마틴 소령으로 복무) ====
    grass = tex_mat("Grass", (0.12, 0.2, 0.06), (0.2, 0.3, 0.1), scale=3, bump=0.3)
    box("RGround", (RX, 0, -0.05), (40, 40, 0.1), grass)
    marble = lib.mat("Marble", (0.9, 0.89, 0.86), rough=0.35)
    stone = empty("Headstone", (RX, 0, 0))
    hs = box("HeadstoneSlab", (0, 0, 0.45), (0.62, 0.12, 0.9), marble)
    hs.parent = stone
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.31, depth=0.116, location=(0, 0, 0.9))
    top = bpy.context.object
    top.rotation_euler.x = math.pi / 2
    top.data.materials.append(marble)
    top.parent = stone
    carve = lib.mat("Carve", (0.12, 0.12, 0.13), rough=0.7)
    for k, (txt, z, sz) in enumerate([("GLYNDWR MICHAEL", 0.78, 0.045), ("SERVED AS", 0.66, 0.03),
                                      ("MAJOR WILLIAM MARTIN, RM", 0.58, 0.032)]):
        t_ = text_obj(f"Carve{k}", txt, (RX, -0.062, z), sz, carve)
        if k == 0:
            name_t = t_
    for k in range(10):  # 뒤쪽 다른 묘비들
        box(f"Grave{k}", (RX - 6 + (k % 5) * 3 + rnd.uniform(-0.3, 0.3), 3 + (k // 5) * 3, 0.4), (0.55, 0.1, 0.8), marble)
    flower = lib.mat("Flower", (0.85, 0.1, 0.15), rough=0.6)
    for k in range(9):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.035, location=(RX - 0.2 + k * 0.05, -0.2 + (k % 3) * 0.03, 0.04))
        bpy.context.object.data.materials.append(flower)
    f12 = C.word(12, "묘비에")
    gold_glow = M.emit_mat("NameGlow", (1.0, 0.8, 0.3), 0.0)
    name_t.data.materials[0] = gold_glow
    eg = gold_glow.node_tree.nodes["Principled BSDF"]
    eg.inputs["Base Color"].default_value = (0.12, 0.12, 0.13, 1)
    eg.inputs["Emission Strength"].keyframe_insert("default_value", frame=f12)
    eg.inputs["Emission Strength"].default_value = 2.5
    eg.inputs["Emission Strength"].keyframe_insert("default_value", frame=f12 + 12)

    # ==== 컷 ====
    T = Cutter(frames)
    T.add(1, (hand.x + 0.9, hand.y - 1.3, 0.62), case.location + V((-0.15, 0, -0.16)), lens=35, push=0.12, fstop=3.5)  # 훅: 물에 뜬 가방과 사슬
    T.add(f_off, (1.0, -3.8, 1.7), (1.1, 1.2, 0.3), lens=22, push=0.08)                         # 구명조끼 장교와 어부
    T.add(C.start(1), (-24, -46, 14), (0, 60, 0), lens=30, push=0.05)                            # 새벽 우엘바 앞바다 전경
    T.add(C.start(2), (TX - 0.9, -1.3, 1.5), (TX - 0.2, 0.0, 0.85), lens=32, push=0.06)          # 책상 위 열린 가방과 편지
    T.add(C.word(2, "비밀"), (TX + 0.12, -0.55, 1.2), (TX + 0.05, -0.1, 0.78), lens=45, push=0.05, fstop=3.5)  # 편지 클로즈업
    T.add(f3, (TX + 0.05, -0.42, 1.05), (TX + 0.05, -0.15, 0.78), lens=50, push=0.04, fstop=4)   # 그리스·사르데냐 밑줄
    T.add(C.word(3, "상륙한다는"), (GX + 39, -80, 110), (GX + 39, 6, 0), lens=24, push=0.04)       # 지도: 가짜 상륙 계획
    T.add(C.start(4), (TX, -2.6, 1.45), (TX, 0.4, 1.25), lens=32, push=0.06)                    # 편지를 건네는 장면
    T.add(C.start(5), (GX + 39, -70, 120), (GX + 39, 12, 0), lens=24, push=0.04)                 # 지도: 독일군 이동
    T.add(C.start(6), (TX + 0.05, -0.55, 1.25), (TX + 0.05, -0.12, 0.78), lens=40, push=0.06)   # 편지 위 붉은 X
    T.add(f7, (UX + 6, -26, 2.5), (UX, -4, 1.5), lens=32, push=0.06)                            # 떠오르는 잠수함
    T.add(C.word(7, "띄워"), (UX + 2.2, -10.5, 2.6), (UX + 0.2, -6, 1.8), lens=32, push=0.06)   # 갑판 위 강철 통과 수병
    T.add(C.start(8), (PX + 0.35, -0.55, 0.62), (PX + 0.0, 0.0, 0.0), lens=32, push=0.08, fstop=4)  # 주머니 소지품
    T.add(C.word(8, "극장표까지"), (PX + 0.32, -0.32, 0.22), (PX + 0.21, -0.08, 0.0), lens=45, push=0.06, fstop=3)
    T.add(f9, (GX + 50, -70, 70), (GX + 40, 0, 0), lens=34, push=0.06)                           # 지도: 진짜 목표 시칠리아
    T.add(f10, (LX + 3, -6, 4.0), (LX, 25, 0.5), lens=30, push=0.06)                            # 해변으로 오는 상륙정
    T.add(C.word(10, "상륙합니다"), (LX + 1.5, -3, 0.5), (LX, 20, 1.2), lens=26, push=0.08)
    T.add(C.start(11), (RX + 2.2, -4.5, 1.6), (RX, 0.5, 0.6), lens=32, push=0.05)               # 묘지
    T.add(C.word(11, "글린도어"), (RX + 0.25, -1.05, 0.8), (RX, -0.06, 0.7), lens=40, push=0.05, fstop=4)  # 묘비 글자
    T.add(C.start(12), (RX - 0.9, -2.2, 0.55), (RX, 0, 0.62), lens=35, push=0.06)
    T.add(f12, (RX + 0.1, -0.75, 0.8), (RX, -0.06, 0.74), lens=45, push=0.05, fstop=4)
    T.add(C.start(13), (RX + 1.2, -3.0, 1.0), (RX, 0, 0.55), lens=32, push=0.08)
    T.build()

    sc["checks"] = json.dumps([
        [12, ["CaseBody"]], [f_off + 6, ["MaeWest", "FisherHead"]], [C.word(2, "비밀") + 4, ["Letter1Page"]],
        [f3 + 6, ["Letter1Page"]], [C.word(3, "상륙한다는") + 8, ["LandGreece", "LandSardinia"]],
        [C.start(4) + 10, ["SpanishHead", "GermanHead"]], [C.start(5) + 30, ["GerUnit2", "GerUnit0"]],
        [f7 + 32, ["SubTower"]], [C.word(7, "띄워") + 4, ["Canister", "Sailor0Head"]], [C.start(8) + 6, ["Photo"]],
        [C.word(8, "극장표까지") + 4, ["Ticket0"]], [f9 + 20, ["LandSicily"]], [f10 + 10, ["CraftRamp3"]],
        [C.word(11, "글린도어") + 4, ["HeadstoneSlab"]], [C.start(13) + 8, ["HeadstoneSlab"]]])
    return 1, frames


SHOTS11 = {"ep11_mincemeat": ep11_mincemeat}
