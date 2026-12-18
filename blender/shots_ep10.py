"""10편 '마른의 택시' (1914. 9. 6 밤) — 화면 표준 v2: 카메라 여러 대(컷) + 클로즈업. 1단위 = 1m.

구역: P(원점) 앵발리드 광장 밤 · G(x=-300) 지도(파리·독일군·철도·택시 길) · R(x=200) 밤길 행렬과 기차
      C(x=300) 요금 동전 · M(x=400) 군사 박물관
택시는 르노 AG1 랜덜릿(1905~10): 앞이 -Y. 주인공 택시만 실제 물체, 나머지는 컬렉션 인스턴스(가볍게)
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

V = Vector
GX, RX, CX, MX = -300.0, 200.0, 300.0, 400.0


# ---------- 택시 (르노 AG1) ----------
def _bonnet(name, mat_):
    """르노 특유의 앞으로 기운 석탄통 모양 보닛 (앞이 낮음)"""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.object
    o.name = name
    for v in o.data.vertices:
        x, y, z = v.co
        v.co = V((x * 0.86, -1.42 + y * 0.72, 0.78 + z * 0.36))
        if y < 0 and z > 0:  # 앞쪽 윗모서리를 낮춤
            v.co.z -= 0.2
            v.co.x *= 0.85
    o.data.materials.append(mat_)
    return o


def build_taxi(prefix, coll, mats, meter=False):
    """택시 한 대를 coll 컬렉션에 (원점 기준, 앞 -Y). 돌려받는 것: 이름별 물체 사전"""
    red, black, brass, wood, glass, tire, lamp, seat = (mats[k] for k in
                                                       ("red", "black", "brass", "wood", "glass", "tire", "lamp", "seat"))
    made = {}

    def add(o, key_=None):
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
        if key_:
            made[key_] = o
        return o

    def cube(nm, c, s, m_):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c)
        o = bpy.context.object
        o.name = prefix + nm
        o.scale = s
        o.data.materials.append(m_)
        return add(o, nm)

    cube("Chassis", (0, 0.05, 0.48), (1.25, 3.5, 0.1), black)
    for k, (x, y) in enumerate([(-0.72, -1.15), (0.72, -1.15), (-0.72, 1.2), (0.72, 1.2)]):
        hub = bpy.data.objects.new(f"{prefix}Wheel{k}", None)
        coll.objects.link(hub)
        hub.location = (x, y, 0.42)
        made[f"Wheel{k}"] = hub
        bpy.ops.mesh.primitive_torus_add(major_radius=0.37, minor_radius=0.055, location=(0, 0, 0))
        t = bpy.context.object
        t.rotation_euler.y = math.pi / 2
        t.data.materials.append(tire)
        add(t).parent = hub
        bpy.ops.mesh.primitive_torus_add(major_radius=0.31, minor_radius=0.025, location=(0, 0, 0))
        r = bpy.context.object
        r.rotation_euler.y = math.pi / 2
        r.data.materials.append(wood)
        add(r).parent = hub
        for sp in range(10):  # 나무 바퀴살 10개
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.017, depth=0.6, location=(0, 0, 0))
            s_ = bpy.context.object
            s_.rotation_euler = (sp * math.pi / 10, 0, 0)
            s_.data.materials.append(wood)
            add(s_).parent = hub
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.06, depth=0.12, location=(0, 0, 0))
        hb = bpy.context.object
        hb.rotation_euler.y = math.pi / 2
        hb.data.materials.append(brass)
        add(hb).parent = hub
    # 흙받기(바퀴 위 곡선 판) + 발판
    for x in (-0.72, 0.72):
        for y in (-1.15, 1.2):
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.46, depth=0.16, location=(x, y, 0.42),
                                                end_fill_type="NOTHING")
            f_ = bpy.context.object
            f_.rotation_euler.y = math.pi / 2
            bm = f_.data
            import bmesh
            b = bmesh.new()
            b.from_mesh(bm)
            for v in [v for v in b.verts if v.co.x < 0.05]:  # 아래 절반을 지워 반원 흙받기로 (로컬 x = 세계 -z)
                b.verts.remove(v)
            b.to_mesh(bm)
            b.free()
            sol = f_.modifiers.new("s", "SOLIDIFY")
            sol.thickness = 0.02
            f_.data.materials.append(black)
            add(f_)
        cube(f"Board{x}", (x * 1.05, 0.02, 0.52), (0.18, 1.7, 0.04), black)
    _bonnet(prefix + "Bonnet", red)
    add(bpy.context.object, "Bonnet")
    for x in (-0.47, 0.47):  # 보닛 뒤 양옆 라디에이터 (르노 방식)
        cube(f"Radiator{x}", (x, -1.02, 0.86), (0.04, 0.16, 0.42), brass)
        for k in range(6):
            cube(f"Rad{x}_{k}", (x * 1.02, -1.02, 0.68 + k * 0.07), (0.01, 0.14, 0.015), black)
    cube("Dash", (0, -0.98, 1.0), (1.05, 0.05, 0.38), wood)
    cube("Seat", (0, -0.55, 0.78), (1.05, 0.5, 0.2), seat)
    cube("SeatBack", (0, -0.32, 1.05), (1.05, 0.08, 0.5), seat)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.02, depth=0.55, location=(0.25, -0.86, 1.1))
    col = bpy.context.object
    col.rotation_euler.x = math.radians(-35)
    col.data.materials.append(black)
    add(col)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.014, location=(0.25, -0.73, 1.33))
    sw = bpy.context.object
    sw.rotation_euler.x = math.radians(55)
    sw.data.materials.append(wood)
    add(sw, "SteerWheel")
    # 뒤 손님 칸 (아래 붉은 차체 + 위 검은 지붕 + 유리창)
    cube("Cabin", (0, 0.75, 1.0), (1.3, 1.55, 0.8), red)
    cube("Roof", (0, 0.35, 2.06), (1.38, 2.5, 0.06), black)  # 기사 자리까지 덮는 지붕
    for x in (-0.63, 0.63):  # 손님 칸 기둥 (창은 열려 있어 군인 머리가 보임)
        for y in (0.02, 1.48):
            cube(f"CPost{x}_{y}", (x, y, 1.72), (0.05, 0.05, 0.64), black)
    cube("CabinBack", (0, 1.5, 1.72), (1.3, 0.04, 0.64), black)
    for x in (-0.62, 0.62):
        cube(f"Post{x}", (x, -0.85, 1.55), (0.04, 0.04, 1.0), black)
    # 전조등 (놋쇠 통 + 렌즈) · 고무공 경적
    for x in (-0.5, 0.5):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.11, depth=0.2, location=(x, -1.82, 0.98))
        hl = bpy.context.object
        hl.rotation_euler.x = math.pi / 2
        hl.data.materials.append(brass)
        add(hl)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.095, location=(x, -1.92, 0.98))
        ln = bpy.context.object
        ln.name = f"{prefix}Lens{x}"
        ln.scale.y = 0.35
        ln.data.materials.append(lamp)
        add(ln, f"Lens{x}")
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.07, radius2=0.015, depth=0.35, location=(0.7, -1.05, 1.18))
    hn = bpy.context.object
    hn.rotation_euler.x = math.pi / 2
    hn.data.materials.append(brass)
    add(hn)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(0.7, -0.84, 1.18))
    bulb = bpy.context.object
    bulb.data.materials.append(black)
    add(bulb)
    # 미터기: 기사 왼쪽 기둥에 붙은 검은 상자 + 흰 숫자판 + 놋쇠 깃발 손잡이
    cube("Meter", (-0.7, -0.88, 1.32), (0.1, 0.2, 0.24), black)
    cube("MeterFace", (-0.756, -0.88, 1.33), (0.01, 0.15, 0.1), mats["face"])
    flag_root = bpy.data.objects.new(prefix + "Flag", None)
    coll.objects.link(flag_root)
    flag_root.location = (-0.7, -0.88, 1.46)
    made["Flag"] = flag_root
    for nm, (c_, s_, m_) in {"FlagArm": ((0, 0, 0.14), (0.02, 0.02, 0.28), brass),
                             "FlagPlate": ((0, 0, 0.29), (0.015, 0.16, 0.1), mats["flagred"])}.items():
        o = cube(nm, (0, 0, 0), s_, m_)
        o.parent = flag_root
        o.location = c_  # 부모 기준 좌표 (역행렬 없이)
    return made


def taxi_mats():
    return {"red": lib.mat("TaxiRed", (0.5, 0.04, 0.03), rough=0.35),
            "black": lib.mat("TaxiBlack", (0.03, 0.03, 0.035), rough=0.35),
            "brass": lib.mat("TaxiBrass", (0.8, 0.58, 0.2), rough=0.25, metal=0.9),
            "wood": lib.mat("TaxiWood", (0.55, 0.33, 0.14), rough=0.5),
            "glass": lib.mat("TaxiGlass", (0.08, 0.12, 0.16), rough=0.05, metal=0.3),
            "tire": lib.mat("TaxiTire", (0.02, 0.02, 0.02), rough=0.7),
            "lamp": M.emit_mat("TaxiLamp", (1.0, 0.85, 0.55), 12.0),
            "seat": lib.mat("TaxiSeat", (0.12, 0.06, 0.03), rough=0.6),
            "face": lib.mat("MeterFace", (0.9, 0.88, 0.8), rough=0.5),
            "flagred": lib.mat("FlagRed", (0.75, 0.05, 0.05), rough=0.5)}


def instance(coll, name, loc, rot_z=0.0):
    e = bpy.data.objects.new(name, None)
    e.instance_type = "COLLECTION"
    e.instance_collection = coll
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    e.rotation_euler.z = rot_z
    return e


def text_obj(name, body, loc, size, mat_, rot=(math.pi / 2, 0, 0)):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = 0.002
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    cu.materials.append(mat_)
    return o


def curve_line(name, pts, mat_, width=0.25, z=0.1):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, (x, y) in enumerate(pts):
        sp.points[i].co = (x, y, z, 1)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat_)
    return o


def lamp_post(loc, glow):
    x, y = loc
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.07, depth=4.2, location=(x, y, 2.1))
    p = bpy.context.object
    p.data.materials.append(lib.mat("LampIron", (0.05, 0.06, 0.06), rough=0.4))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(x, y, 4.35))
    g = bpy.context.object
    g.data.materials.append(glow)
    L = bpy.data.lights.new("LampLight", "POINT")
    L.energy, L.color, L.shadow_soft_size = 900, (1.0, 0.75, 0.42), 0.3
    lo = bpy.data.objects.new("LampLight", L)
    bpy.context.collection.objects.link(lo)
    lo.location = (x, y, 4.1)


def ep10_marne(frames=1700, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep10-marne", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(10)
    sc = bpy.context.scene
    sc["own_lights"] = 1
    sc["night"] = 1
    sc["sat"], sc["light"], sc["agx_look"], sc["exposure"] = 1.3, 1.0, "AgX - Punchy", 0.2
    lib.world((0.02, 0.03, 0.08), 1.0)
    moon = lib.sun(rot=(math.radians(50), 0, math.radians(150)), energy=1.8, color=(0.55, 0.65, 1.0), angle=2)

    # ---- 택시 원본 컬렉션 (인스턴스용, 장면 밖에 둠) ----
    mats = taxi_mats()
    tcol = bpy.data.collections.new("TaxiCol")
    made_i = build_taxi("I", tcol, mats)
    lit = bpy.data.collections.new("TaxiLitCol")  # 전조등 빛까지 있는 택시 (밤길 행렬)
    sub = bpy.data.objects.new("LitBody", None)
    sub.instance_type = "COLLECTION"
    sub.instance_collection = tcol
    lit.objects.link(sub)
    for x in (-0.5, 0.5):
        Ld = bpy.data.lights.new("HeadL", "SPOT")
        Ld.energy, Ld.color, Ld.spot_size, Ld.spot_blend = 260, (1.0, 0.85, 0.55), math.radians(50), 0.6
        lo = bpy.data.objects.new("HeadL", Ld)
        lit.objects.link(lo)
        lo.location = (x, -1.95, 0.98)
        lo.rotation_euler = (math.radians(80), 0, 0)  # 앞(-Y)으로 약간 아래를 비춤
        lo.rotation_euler = V((0, -1, -0.18)).to_track_quat("-Z", "Y").to_euler()

    # ==== P: 앵발리드 광장 (밤, 가스등, 금빛 돔) ====
    cob = tex_mat("Cobble", (0.08, 0.085, 0.1), (0.17, 0.17, 0.19), scale=6.0, bump=0.6)
    box("Plaza", (0, 40, -0.05), (160, 200, 0.1), cob)
    stone = tex_mat("Stone", (0.45, 0.42, 0.36), (0.6, 0.56, 0.48), scale=2.0, bump=0.3)
    gold = lib.mat("DomeGold", (0.9, 0.65, 0.2), rough=0.3, metal=0.6, emit=(1.0, 0.7, 0.25), emit_strength=0.8)
    DY = 120.0
    box("Facade", (0, DY, 9), (140, 14, 18), stone)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=14, depth=22, location=(0, DY, 29))
    bpy.context.object.data.materials.append(stone)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=13, location=(0, DY, 40))
    dome = bpy.context.object
    dome.name = "Dome"
    dome.scale.z = 1.35
    dome.data.materials.append(gold)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=2.0, depth=16, location=(0, DY, 64))
    bpy.context.object.data.materials.append(gold)
    flood = lib.area((0, DY - 50, 5), (0, 0, 0), energy=0, size=30, color=(1.0, 0.8, 0.5))
    flood.data.energy = 110000
    flood.rotation_euler = (V((0, DY, 35)) - flood.location).to_track_quat("-Z", "Y").to_euler()
    glow = M.emit_mat("LampGlow", (1.0, 0.78, 0.45), 18.0)
    for x in (-9, 9):
        for y in (-6, 10, 26, 42):
            lamp_post((x, y), glow)
    # 줄지어 선 택시 (앞 -Y = 카메라 쪽) — 주인공은 맨 앞줄 가운데
    rows = []
    for r in range(9):
        for c_ in range(-3, 4):
            if r == 0 and c_ == 0:
                continue
            rows.append(instance(tcol, f"T{r}_{c_}", (c_ * 2.4, r * 5.0 + rnd.uniform(-0.3, 0.3), 0)))
    for r in range(9, 20):  # 먼 줄은 가볍게 더 많이
        for c_ in range(-6, 7):
            rows.append(instance(tcol, f"T{r}_{c_}", (c_ * 2.4, r * 5.0, 0)))
    hero_col = bpy.data.collections.new("HeroTaxi")
    sc.collection.children.link(hero_col)
    hero = build_taxi("Hero", hero_col, mats, meter=True)
    # 주인공 택시 전조등: 훅 첫 순간 '탁' 켜짐 (주인공 전용 재질)
    hlamp = M.emit_mat("HeroLamp", (1.0, 0.85, 0.55), 0.0)
    for x in (-0.5, 0.5):
        hero[f"Lens{x}"].data.materials[0] = hlamp
    e_ = hlamp.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f, v in [(1, 0.0), (8, 0.0), (10, 30.0), (12, 14.0)]:
        e_.default_value = v
        e_.keyframe_insert("default_value", frame=f)
    hspots = []
    for x in (-0.5, 0.5):
        Ld = bpy.data.lights.new("HeroHead", "SPOT")
        Ld.color, Ld.spot_size, Ld.spot_blend = (1.0, 0.85, 0.55), math.radians(55), 0.5
        lo = bpy.data.objects.new("HeroHead", Ld)
        sc.collection.objects.link(lo)
        lo.location = (x, -1.96, 0.98)
        lo.rotation_euler = V((0, -1, -0.15)).to_track_quat("-Z", "Y").to_euler()
        for f, v in [(8, 0), (10, 300)]:
            Ld.energy = v
            Ld.keyframe_insert("energy", frame=f)
        hspots.append(lo)

    # 기사와 군인 다섯 (옆자리 1 · 뒤 칸 3 · 발판 1)
    drv = Hm.human("Driver", "drv", loc=(0.25, -0.5, 0.48), coat=False, skin=(0.8, 0.6, 0.48))
    Hm.pose(drv, "drive", 1)
    sold = []
    for k, (loc, ps) in enumerate([((-0.25, -0.5, 0.48), "sit"), ((-0.36, 0.85, 0.52), "sit"), ((0.0, 0.95, 0.52), "sit"),
                                   ((0.36, 0.85, 0.52), "sit"), ((-0.98, -0.1, 0.54), "stand")]):
        s_ = Hm.human(f"Poilu{k}", "fr", loc=loc, rifle=(k in (0, 4)), coat=True, skin=(0.82, 0.62, 0.48))
        Hm.pose(s_, ps, 1, {"upper_arm.L": (0, 0, 70), "forearm.L": (0, 0, 30)} if k == 4 else None)
        sold.append(s_)

    # ==== G: 지도 (1단위 = 2km) — 파리, 독일군 진격, 철도, 택시 길 ====
    paper = tex_mat("MapPaper", (0.72, 0.66, 0.52), (0.82, 0.77, 0.62), scale=0.08, bump=0.1)
    box("Map", (GX, 10, -0.05), (90, 90, 0.1), paper)
    ml = lib.area((GX + 5, 10, 45), (0, 0, 0), energy=0, size=70, color=(1.0, 0.95, 0.85))
    ml.data.energy = 22000
    river = lib.mat("Marne", (0.15, 0.35, 0.65), rough=0.4)
    curve_line("MarneRiver", [(GX + 42, 22), (GX + 30, 16), (GX + 20, 14), (GX + 12, 8), (GX + 4, 3), (GX, 0)], river, 0.35, 0.02)
    paris, _ = M.pin(V((GX, 0, 0)), 2.5, (1.0, 0.8, 0.2), "ParisPin", radius=1.3, glow=3.0)
    text_obj("ParisLabel", "PARIS", (GX, -3.4, 0.05), 2.2, lib.mat("Ink", (0.1, 0.08, 0.06)), rot=(0, 0, 0))
    redm = M.emit_mat("GermanRed", (0.9, 0.08, 0.05), 3.0)
    arrows = []
    for k, (a, b) in enumerate([((GX + 10, 52), (GX + 6, 26)), ((GX + 28, 50), (GX + 20, 24)), ((GX + 44, 44), (GX + 32, 22))]):
        ar = curve_line(f"GerArrow{k}", [a, ((a[0] + b[0]) / 2 + 2, (a[1] + b[1]) / 2), b], redm, 0.7, 0.3)
        arrows.append(ar)
    front = curve_line("FrontLine", [(GX - 8, 24), (GX + 6, 22), (GX + 20, 21), (GX + 34, 18), (GX + 46, 14)], redm, 0.35, 0.25)
    rail = lib.mat("Rail", (0.25, 0.25, 0.27), rough=0.5)
    rl = curve_line("RailLine", [(GX, 0), (GX + 6, 9), (GX + 12, 16), (GX + 16, 21)], rail, 0.25, 0.08)
    trains = []
    for k in range(2):
        t_ = box(f"MapTrain{k}", (GX + 3 + k * 5, 4.5 + k * 7.5, 0.5), (0.9, 2.2, 0.8), rail)
        t_.rotation_euler.z = math.radians(-34)
        trains.append(t_)
    blue = lib.mat("PoiluBlue", (0.18, 0.28, 0.65), rough=0.5)
    waiting = []
    for k in range(60):  # 파리에서 기다리는 병사 점
        a_ = rnd.uniform(0, 2 * math.pi)
        r_ = rnd.uniform(1.6, 4.2)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(GX + r_ * math.cos(a_), r_ * math.sin(a_), 0.3))
        d_ = bpy.context.object
        d_.name = f"Wait{k}"
        d_.data.materials.append(blue)
        waiting.append(d_)
    goldl = M.emit_mat("TaxiRoute", (1.0, 0.78, 0.15), 5.0)
    route = curve_line("TaxiRoute", [(GX, 0), (GX - 2, 7), (GX + 2, 14), (GX + 3, 21)], goldl, 0.45, 0.35)
    f3, f4 = C.start(3), C.start(4)
    for k, ar in enumerate(arrows):
        M.draw_on(ar, f3 + 4 + k * 4, f3 + 30 + k * 4)
    M.hide_until(front, C.word(3, "코앞"))
    M.hide_until(rl, f4)
    for t_ in trains:
        M.hide_until(t_, f4 + 2)
    for d_ in waiting:
        M.hide_until(d_, C.word(4, "실어") - 2)
    M.draw_on(route, C.word(6, "전선") - 6, C.word(6, "전선") + 30)

    # ==== R: 밤길 — 포플러 가로수 길을 달려오는 택시 행렬 + 옆 철길의 긴 기차 ====
    road = tex_mat("Road", (0.1, 0.09, 0.08), (0.18, 0.16, 0.13), scale=1.5, bump=0.4)
    field = tex_mat("FieldN", (0.04, 0.06, 0.03), (0.08, 0.1, 0.05), scale=0.2, bump=0.3)
    box("RoadBed", (RX, 120, -0.04), (6.0, 420, 0.08), road)
    box("FieldsR", (RX, 120, -0.1), (200, 420, 0.1), field)
    leaf = lib.mat("Poplar", (0.05, 0.12, 0.05), rough=0.9)
    bark = lib.mat("Bark", (0.1, 0.08, 0.06), rough=0.9)
    for y in range(-20, 300, 9):
        for x in (RX - 4.5, RX + 4.5):
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.18, depth=4, location=(x, y, 2))
            bpy.context.object.data.materials.append(bark)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=1.3, location=(x, y, 7))
            t_ = bpy.context.object
            t_.scale = (0.8, 0.8, 2.6)
            t_.data.materials.append(leaf)
    convoy = []
    f5 = C.start(5)
    for k in range(40):
        y0 = 4 + k * 9.0
        e = instance(lit, f"Conv{k}", (RX + 0.0, y0, 0))
        key(e, "location", [(f5 - 30, V((RX, y0 + 60, 0))), (frames, V((RX, y0 - 90, 0)))], "LINEAR")
        convoy.append(e)
    # 철길과 긴 기차 (9문장: 병사 대부분은 기차로)
    RLX = RX + 14
    box("Ballast", (RLX, 120, 0.05), (3.0, 420, 0.1), lib.mat("Ballast", (0.12, 0.11, 0.1)))
    for x in (RLX - 0.72, RLX + 0.72):
        box(f"RailR{x}", (x, 120, 0.15), (0.08, 420, 0.1), lib.mat("Steel", (0.35, 0.35, 0.38), rough=0.3, metal=0.9))
    train = empty("Train", (RLX, 200, 0))
    tblack = lib.mat("Loco", (0.04, 0.04, 0.05), rough=0.4)
    tcar = lib.mat("Wagon", (0.25, 0.14, 0.08), rough=0.7)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.95, depth=7, location=(0, 0, 2.1))
    boiler = bpy.context.object
    boiler.name = "Boiler"
    boiler.rotation_euler.x = math.pi / 2
    boiler.data.materials.append(tblack)
    boiler.parent = train
    loco_l = M.emit_mat("LocoLamp", (1.0, 0.85, 0.5), 20.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(0, -3.6, 2.6))
    bpy.context.object.data.materials.append(loco_l)
    bpy.context.object.parent = train
    box("Cab", (0, 4.0, 2.4), (2.6, 2.4, 3.0), tblack).parent = train
    box("Chimney", (0, -2.4, 3.4), (0.5, 0.5, 1.2), tblack).parent = train
    for k in range(16):
        w = box(f"Wagon{k}", (0, 9.0 + k * 9.6, 1.9), (2.7, 9.0, 2.6), tcar)
        w.parent = train
        for j in range(3):
            win = box(f"WagonWin{k}_{j}", (1.37, 6.0 + k * 9.6 + j * 3.0, 2.2), (0.02, 1.2, 0.7), loco_l)
            win.parent = train
    f9 = C.start(9)
    key(train, "location", [(f9 - 40, V((RLX, 60, 0))), (C.end(9) + 30, V((RLX, -10, 0)))], "LINEAR")

    # 10문장: 길가에서 손 흔드는 파리 사람들 (가스등 아래)
    wavers = []
    for k in range(6):
        w = Hm.human(f"Parisian{k}", "civ", loc=(RX - 3.4 - (k % 2) * 0.9, -6 + k * 1.6, 0), rot_z=math.radians(60),
                     coat=True, cloth=[(0.35, 0.18, 0.12), (0.15, 0.2, 0.32), (0.3, 0.28, 0.22)][k % 3], lod=1)
        for f_, ps in [(1, "stand"), (C.start(10), "wave"), (C.start(10) + 10, "stand"), (C.start(10) + 20, "wave"),
                       (C.start(10) + 30, "stand"), (C.start(10) + 40, "wave")]:
            Hm.pose(w, ps, f_ + k * 2)
        wavers.append(w)
    lamp_post((RX - 3.6, 0.0), glow)
    lamp_post((RX - 3.6, 8.0), glow)

    # ==== 미터기 숫자 (주인공 택시 숫자판 앞에 붙임): 깃발이 내려가면 요금이 올라감 ====
    ink = lib.mat("MeterInk", (0.05, 0.05, 0.05), rough=0.5)
    f7m = C.word(7, "미터기")
    fares = ["0,75", "1,25", "3,40", "8,95", "17,60", "35,20"]
    digits = []
    for k, s_ in enumerate(fares):
        t_ = text_obj(f"Fare{k}", s_, (-0.768, -0.88, 1.33), 0.06, ink, rot=(math.pi / 2, 0, -math.pi / 2))
        f_on = 1 if k == 0 else f7m + 6 + (k - 1) * 9
        f_off = f7m + 6 + k * 9 if k < len(fares) - 1 else frames + 1
        M.hide_until(t_, f_on)
        if f_off <= frames:
            M.hide_from(t_, f_off)
        digits.append(t_)
    flag = hero["Flag"]
    key(flag, "rotation_euler", [(f7m, V((0, 0, 0))), (f7m + 5, V((math.radians(-95), 0, 0)))])

    # ==== C: 요금 70,012프랑 — 금화 더미가 쌓임 ====
    wood_t = tex_mat("Desk", (0.2, 0.1, 0.05), (0.35, 0.2, 0.1), scale=5.0, bump=0.2, axis="X")
    box("Desk", (CX, 0, -0.03), (1.6, 1.2, 0.06), wood_t)
    coin_m = lib.mat("Franc", (0.9, 0.68, 0.25), rough=0.25, metal=1.0)
    f8 = C.word(8, "칠만")
    stacks = []
    for k in range(18):
        x = CX - 0.55 + (k % 6) * 0.22
        y = -0.3 + (k // 6) * 0.26
        st = empty(f"Stack{k}", (x, y, 0))
        hmax = rnd.randint(8, 22)
        for j in range(hmax):
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.075, depth=0.012, location=(x, y, 0.006 + j * 0.013))
            cn = bpy.context.object
            cn.name = f"Coin{k}_{j}"
            cn.data.materials.append(coin_m)
            cn.rotation_euler.z = rnd.uniform(0, 3)
            M.hide_until(cn, f8 + int(j * 1.6) + k)
        stacks.append(st)
    note = lib.mat("Bill", (0.78, 0.74, 0.62), rough=0.7)
    box("Receipt", (CX + 0.42, 0.35, 0.004), (0.3, 0.42, 0.004), note)
    text_obj("ReceiptText", "70 012 F", (CX + 0.42, 0.3, 0.008), 0.055, ink, rot=(0, 0, 0))

    # ==== M: 군사 박물관 — 받침대 위 택시 한 대 ====
    floor_m = tex_mat("MuseumFloor", (0.32, 0.28, 0.22), (0.42, 0.37, 0.29), scale=3.0, bump=0.1)
    box("MuseumFloor", (MX, 0, -0.05), (30, 30, 0.1), floor_m)
    box("MuseumWall", (MX, 8, 4), (30, 0.4, 8), lib.mat("MuseumWall", (0.55, 0.5, 0.42), rough=0.8))
    box("Plinth", (MX, 0, 0.1), (3.4, 5.0, 0.2), lib.mat("Plinth", (0.1, 0.1, 0.11), rough=0.4))
    instance(tcol, "MuseumTaxi", (MX, 0, 0.2))
    for x in (-2.2, 2.2):
        for y in (-3.0, 3.0):
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.04, depth=0.9, location=(MX + x, y, 0.45))
            bpy.context.object.data.materials.append(mats["brass"])
    rope = lib.mat("Rope", (0.55, 0.05, 0.06), rough=0.7)
    curve_line("Rope1", [(MX - 2.2, -3.0), (MX, -3.05), (MX + 2.2, -3.0)], rope, 0.025, 0.82)
    box("Plaque", (MX + 1.0, -3.3, 0.55), (0.6, 0.05, 0.4), lib.mat("PlaqueBrass", (0.75, 0.55, 0.22), rough=0.3, metal=0.9))
    text_obj("PlaqueText", "TAXI DE LA MARNE\n1914", (MX + 1.0, -3.33, 0.56), 0.07, ink)
    for x in (-2.5, 2.5):
        sp_ = lib.area((MX + x, -3.5, 6), (0, 0, 0), energy=0, size=1.0, color=(1.0, 0.85, 0.65))
        sp_.data.energy = 1800
        sp_.rotation_euler = (V((MX, 0, 1)) - sp_.location).to_track_quat("-Z", "Y").to_euler()

    # 바퀴는 달리는 장면에서 돎 (원본 컬렉션 바퀴 → 모든 인스턴스)
    for k in range(4):
        w = made_i[f"Wheel{k}"]
        key(w, "rotation_euler", [(1, V((0, 0, 0))), (frames, V((-frames * 0.6, 0, 0)))], "LINEAR")

    for k in range(4):
        key(hero[f"Wheel{k}"], "rotation_euler", [(1, V((0, 0, 0))), (frames, V((-frames * 0.25, 0, 0)))], "LINEAR")

    # ==== 컷 ====
    T = Cutter(frames)
    T.add(1, (0.55, -4.2, 1.2), (0.0, -1.2, 1.08), lens=30, push=0.12)                         # 훅: 전조등이 '탁' 켜지며 기사와 군인
    T.add(C.word(0, "군인"), (-3.6, -5.2, 2.0), (-0.1, -0.2, 1.2), lens=30, push=0.08)           # 다섯 명이 탄 택시(앞모습 비스듬히)
    T.add(C.start(1), (-4.5, -24, 7), (0, 30, 14), lens=26, push=0.05)                           # 광장과 금빛 돔
    T.add(C.word(1, "앵발리드"), (6, -9, 3.0), (0, 40, 20), lens=40, push=0.05)                    # 돔 아래 택시 줄
    T.add(C.start(2), (0, -16, 24), (0, 20, 0), lens=26, push=0.04)                             # 위에서 본 택시 630대
    T.add(C.start(3), (GX + 10, -26, 40), (GX + 14, 22, 0), lens=30, push=0.05)                # 지도: 독일군 진격
    T.add(C.start(4), (GX + 4, -16, 24), (GX + 4, 2, 0), lens=30, push=0.06)                   # 지도: 철도 두 줄 · 기다리는 병사
    T.add(C.start(5), (RX + 1.2, -14, 1.2), (RX, 20, 1.5), lens=35, push=0.06)                 # 밤길: 달려오는 택시 행렬
    T.add(C.word(5, "시속"), (-1.55, -2.35, 0.55), (-0.72, -1.15, 0.42), lens=35, push=0.05)        # 돌아가는 나무 바퀴(주인공 택시)
    T.add(C.start(6), (RX - 8, -30, 14), (RX, 40, 0), lens=30, push=0.05)                      # 가로수 사이 전조등 행렬
    T.add(C.word(6, "전선"), (GX + 2, -12, 26), (GX + 1, 10, 0), lens=30, push=0.05)            # 지도: 금빛 택시 길
    T.add(C.start(7), (-1.9, -2.3, 1.7), (-0.3, -0.7, 1.35), lens=32, push=0.06)              # 기사 자리
    T.add(f7m, (-1.25, -1.05, 1.36), (-0.76, -0.88, 1.29), lens=45, push=0.06, fstop=2.8)      # 미터기 클로즈업
    T.add(C.start(8), (-1.05, -1.0, 1.34), (-0.76, -0.88, 1.29), lens=50, push=0.05, fstop=2.8)  # 숫자판 더 가까이
    T.add(f8, (CX + 0.2, -1.25, 0.75), (CX - 0.05, 0.05, 0.05), lens=35, push=0.08, fstop=3.5)  # 쌓이는 금화
    T.add(C.start(9), (RX + 28, -40, 18), (RX + 6, 40, 0), lens=30, push=0.04)                 # 긴 기차와 작은 택시 행렬
    T.add(C.word(9, "택시가"), (RX + 6, -12, 1.6), (RX + 5, 10, 1.6), lens=30, push=0.06)        # 기차 옆을 지나는 택시
    T.add(C.start(10), (RX - 2.0, -9, 1.6), (RX - 3.6, -2, 1.5), lens=32, push=0.06)           # 손 흔드는 파리 사람들
    T.add(C.word(10, "영웅"), (0.9, -4.6, 0.55), (0.0, -1.0, 0.95), lens=28, push=0.06)          # 아래서 본 주인공 택시
    T.add(C.start(11), (MX - 5.5, -9, 3.2), (MX, 0, 1.2), lens=32, push=0.05)                  # 박물관
    T.add(C.word(11, "서"), (MX + 1.6, -5.2, 1.2), (MX + 0.4, -1.4, 1.0), lens=38, push=0.06)   # 받침대 위 택시와 동판
    T.add(C.start(12), (MX + 0.4, -5.8, 1.3), (MX, -1.0, 0.7), lens=32, push=0.08)
    T.build()

    sc["checks"] = json.dumps([
        [12, ["DriverHead", "HeroLens0.5"]], [C.word(0, "군인") + 6, ["Poilu4Head", "Poilu0Head"]],
        [C.start(1) + 10, ["Dome"]], [C.start(2) + 10, ["HeroBonnet"]],
        [C.start(3) + 40, ["GerArrow1", "ParisPin"]], [C.word(4, "실어") + 6, ["MapTrain1", "ParisPin"]],
        [C.word(5, "시속") + 4, ["HeroWheel0"]], [C.word(6, "전선") + 20, ["TaxiRoute"]],
        [f7m + 20, ["HeroMeterFace"]], [f8 + 30, ["Receipt"]], [C.start(9) + 30, ["Boiler"]],
        [C.start(10) + 10, ["Parisian2Head"]], [C.word(10, "영웅") + 6, ["HeroBonnet"]],
        [C.word(11, "서") + 6, ["Plaque"]], [C.start(12) + 10, ["Plaque"]]])
    return 1, frames


SHOTS10 = {"ep10_marne": ep10_marne}
