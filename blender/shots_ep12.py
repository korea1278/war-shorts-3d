"""12편 '곰 병사 보이텍' (1944 몬테카시노) — 화면 표준 v2: 카메라 여러 대(컷) + 클로즈업. 1단위 = 1m.

구역: B(원점) 몬테카시노 산비탈 보급로(트럭·25파운드 포·포탄 상자·멀리 수도원 폐허) · I(x=-200) 1942 이란 천막촌
      S(x=200) 항구 부두와 배 · P(x=300) 책상(봉급 장부·도장) · E(x=400) 부대 마크와 상병 계급장 · Z(x=500) 에든버러 동물원
곰은 기본 도형으로 만든 갈색 곰(앞 -Y, 두 발로 섬) — 팔·다리는 회전축(빈 물체)에 달려 걷기·상자 들기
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
from shots_ep09 import Cutter, box, empty, key, tex_mat
from shots_ep10 import curve_line, text_obj

V = Vector
IX, SX, PX, EX, ZX = -200.0, 200.0, 300.0, 400.0, 500.0


# ---------- 곰 ----------
def fur_mat(name="Fur", c1=(0.12, 0.06, 0.025), c2=(0.3, 0.16, 0.07)):
    m = tex_mat(name, c1, c2, scale=45, bump=0.8)
    p = m.node_tree.nodes["Principled BSDF"]
    try:
        p.inputs["Sheen Weight"].default_value = 0.8
        p.inputs["Sheen Tint"].default_value = (1.0, 0.8, 0.6, 1)
    except Exception:
        pass
    return m


def _ell(name, loc, scale, m_, parent):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(m_)
    for p in o.data.polygons:
        p.use_smooth = True
    o.parent = parent
    return o


def bear(name, loc, size=1.0, fur=None, muzzle=None, black=None, crate=False, wood=None):
    """두 발로 선 갈색 곰 (앞 -Y). 돌려받는 것: dict(root, legL, legR, armL, armR, head, crate)"""
    root = empty(name, loc)
    root.scale = (size, size, size)
    P = {"root": root}
    _ell(name + "Belly", (0, 0, 0.95), (0.4, 0.33, 0.5), fur, root)
    _ell(name + "Chest", (0, -0.02, 1.32), (0.36, 0.3, 0.32), fur, root)
    head = empty(name + "HeadPivot", (0, -0.06, 1.6))
    head.parent = root
    P["head"] = head
    _ell(name + "Head", (0, 0, 0.05), (0.2, 0.21, 0.19), fur, head)
    _ell(name + "Snout", (0, -0.19, 0.0), (0.1, 0.12, 0.085), muzzle, head)
    _ell(name + "Nose", (0, -0.3, 0.03), (0.04, 0.03, 0.03), black, head)
    for sx in (-1, 1):
        _ell(f"{name}Eye{sx}", (sx * 0.075, -0.165, 0.1), (0.022, 0.015, 0.024), black, head)
        _ell(f"{name}Ear{sx}", (sx * 0.14, 0.02, 0.22), (0.06, 0.035, 0.06), fur, head)
        hip = empty(f"{name}Hip{sx}", (sx * 0.17, 0, 0.72))
        hip.parent = root
        _ell(f"{name}Leg{sx}", (0, 0, -0.34), (0.14, 0.15, 0.38), fur, hip)
        _ell(f"{name}Foot{sx}", (0, -0.08, -0.69), (0.12, 0.19, 0.06), fur, hip)
        P["legL" if sx > 0 else "legR"] = hip
        sh = empty(f"{name}Shoulder{sx}", (sx * 0.3, -0.04, 1.4))
        sh.parent = root
        _ell(f"{name}Arm{sx}", (0, -0.2, -0.12), (0.1, 0.26, 0.11), fur, sh).rotation_euler.x = math.radians(25)
        _ell(f"{name}Paw{sx}", (0, -0.42, -0.24), (0.09, 0.09, 0.07), fur, sh)
        P["armL" if sx > 0 else "armR"] = sh
    P["crate"] = None
    P["crate_parts"] = []
    if crate:
        c = box(name + "Crate", (0, -0.5, 1.15), (0.66, 0.36, 0.34), wood)
        c.parent = root
        P["crate_parts"].append(c)
        for sx in (-1, 1):  # 밧줄 손잡이
            bpy.ops.mesh.primitive_torus_add(major_radius=0.06, minor_radius=0.012, location=(sx * 0.34, -0.5, 1.2))
            r = bpy.context.object
            r.rotation_euler.y = math.pi / 2
            r.data.materials.append(lib.mat("Rope", (0.55, 0.45, 0.3), rough=0.9))
            r.parent = root
            P["crate_parts"].append(r)
        t = text_obj(name + "Stencil", "25 PDR", (0, -0.685, 1.15), 0.075, lib.mat("Stencil", (0.9, 0.88, 0.75), rough=0.8))
        t.parent = root
        P["crate_parts"].append(t)
        P["crate"] = c
    return P


def bear_walk(P, path, f0, f1, step=9, swing=22, gz=None):
    """경로를 따라 걷기 (다리 번갈아 흔들기). gz가 있으면 걸음마다 땅 높이에 발을 맞춤(공중에 뜨지 않게)"""
    root = P["root"]
    a, b = V(path[0]), V(path[1])
    if gz is None:
        key(root, "location", [(f0, a), (f1, b)], "LINEAR")
    else:
        kv = []
        for f in list(range(f0, f1, 3)) + [f1]:
            t = (f - f0) / max(1, f1 - f0)
            p = a.lerp(b, t)
            kv.append((f, V((p.x, p.y, gz(p.x, p.y)))))
        key(root, "location", kv, "LINEAR")
    k = 0
    for f in range(f0, f1 + 1, step):
        s = 1 if k % 2 else -1
        for leg, sg in ((P["legL"], s), (P["legR"], -s)):
            leg.rotation_euler.x = math.radians(swing * sg)
            leg.keyframe_insert("rotation_euler", frame=f)
        k += 1
    for leg in (P["legL"], P["legR"]):
        leg.rotation_euler.x = 0
        leg.keyframe_insert("rotation_euler", frame=f1 + 4)


def bear_still(P, f):
    for leg in (P["legL"], P["legR"]):
        leg.rotation_euler.x = 0
        leg.keyframe_insert("rotation_euler", frame=f)


# ---------- 소품 ----------
def truck(loc, olive, black, wood, rot_z=0.0):
    root = empty("Truck", loc)
    root.rotation_euler.z = rot_z
    for nm, c, s, m_ in [("Cab", (0, -2.2, 1.45), (2.2, 1.6, 1.5), olive), ("Hood", (0, -3.4, 1.15), (1.7, 1.0, 0.9), olive),
                         ("Bed", (0, 0.6, 1.05), (2.3, 4.0, 0.15), wood), ("BedSide", (1.12, 0.6, 1.45), (0.06, 4.0, 0.7), wood),
                         ("BedSide2", (-1.12, 0.6, 1.45), (0.06, 4.0, 0.7), wood), ("Wind", (0, -3.0, 1.95), (1.9, 0.05, 0.6), black)]:
        box("Truck" + nm, c, s, m_).parent = root
    for x in (-1.05, 1.05):
        for y in (-3.0, 0.2, 1.7):
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.48, depth=0.3, location=(x, y, 0.48))
            w = bpy.context.object
            w.rotation_euler.y = math.pi / 2
            w.data.materials.append(black)
            w.parent = root
    for k in range(6):
        c = box(f"BedCrate{k}", (-0.5 + (k % 2) * 1.0, -0.6 + (k // 2) * 1.1, 1.35), (0.66, 0.36, 0.34), wood)
        c.parent = root
    return root


def gun25(loc, olive, black, rot_z=0.0):
    """25파운드 야포 (바퀴 둘·방패·포신) — 포구는 +Y(산 쪽)"""
    root = empty("Gun25", loc)
    root.rotation_euler.z = rot_z
    for x in (-0.85, 0.85):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.6, depth=0.22, location=(x, 0, 0.6))
        w = bpy.context.object
        w.rotation_euler.y = math.pi / 2
        w.data.materials.append(black)
        w.parent = root
    box("GunShield", (0, 0.25, 1.1), (1.9, 0.06, 1.0), olive).parent = root
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.07, depth=2.6, location=(0, 1.3, 1.25))
    b = bpy.context.object
    b.name = "GunBarrel"
    b.rotation_euler.x = math.radians(78)
    b.data.materials.append(olive)
    b.parent = root
    box("GunTrail", (0, -1.4, 0.45), (0.3, 2.8, 0.2), olive).parent = root
    return root


def ep12_wojtek(frames=1800, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep12-wojtek", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(12)
    sc = bpy.context.scene
    sc["own_lights"] = 1
    sc["sat"], sc["light"], sc["agx_look"], sc["exposure"] = 1.3, 1.0, "AgX - Punchy", 0.0
    lib.world((0.5, 0.6, 0.75), 1.0)

    # 해: 5월 이탈리아 → 11문장부터 스코틀랜드 흐린 날
    sun = lib.sun(rot=(math.radians(50), 0, math.radians(-140)), energy=3.4, color=(1.0, 0.92, 0.8), angle=2)
    for f, e, col in [(1, 3.4, (1.0, 0.92, 0.8)), (C.start(11) - 1, 3.4, (1.0, 0.92, 0.8)), (C.start(11), 1.4, (0.8, 0.85, 0.95))]:
        sun.data.energy = e
        sun.data.color = col
        sun.data.keyframe_insert("energy", frame=f)
        sun.data.keyframe_insert("color", frame=f)

    fur = fur_mat()
    muzzle = lib.mat("Muzzle", (0.42, 0.3, 0.18), rough=0.8)
    black = lib.mat("BearBlack", (0.02, 0.02, 0.02), rough=0.3)
    wood = tex_mat("CrateWood", (0.22, 0.15, 0.07), (0.36, 0.25, 0.12), scale=9.0, bump=0.3, axis="X")
    olive = lib.mat("Olive", (0.2, 0.22, 0.12), rough=0.6)
    tyre = lib.mat("Tyre", (0.03, 0.03, 0.03), rough=0.7)

    # ==== B: 몬테카시노 산비탈 보급로 ====
    g = lib.ground(size=120, slope=0.12, noise=1.0, color=(0.3, 0.28, 0.2), detail=120, seed=12)
    for o in (g,):
        o["nobevel"] = 1
    def gz(x, y):
        return lib.ground_height(g, x, y)

    lib.rocks(g, n=30, area=(-16, 16, -12, 30), seed=12, avoid=lambda y: 0.0)
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=70, depth=55, location=(0, 150, 20))
    mt = bpy.context.object
    mt.name = "MonteCassino"
    mt.scale.y = 0.6
    mt.data.materials.append(tex_mat("Mount", (0.25, 0.27, 0.2), (0.4, 0.4, 0.3), scale=0.08, bump=0.5))
    stone = lib.mat("AbbeyStone", (0.75, 0.72, 0.65), rough=0.8)
    for k in range(9):  # 꼭대기 수도원 폐허 (부서진 벽)
        box(f"Ruin{k}", (-9 + k * 2.3 + rnd.uniform(-0.4, 0.4), 150 + rnd.uniform(-3, 3), 49 + rnd.uniform(0, 3)),
            (1.6, 6, rnd.uniform(3, 8)), stone)
    for k in range(3):
        lib.smoke((rnd.uniform(-20, 20), 120 + k * 10, 35), radius=8, density=0.12, color=(0.45, 0.43, 0.4), seed=k)
    tr = truck((-3.5, 13.5, lib.ground_height(g, -3.5, 13.5)), olive, tyre, wood, rot_z=math.radians(15))
    gx, gy = 3.5, -7.5
    gun = gun25((gx, gy, lib.ground_height(g, gx, gy)), olive, tyre)
    stack = []
    for k in range(6):  # 포 옆에 쌓이는 상자
        c = box(f"Stack{k}", (gx - 2.0 + (k % 3) * 0.7, gy + 0.2 + (k // 3) * 0.4, lib.ground_height(g, gx - 2, gy) + 0.17 + (k // 3) * 0.0),
                (0.66, 0.36, 0.34), wood)
        stack.append(c)
    flash = M.emit_mat("Muzzle", (1.0, 0.7, 0.3), 0.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(gx, gy + 2.6, lib.ground_height(g, gx, gy) + 3.8))
    fl = bpy.context.object
    fl.name = "MuzzleFlash"
    fl.data.materials.append(flash)
    fe = flash.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    f7 = C.start(7)
    for k in range(4):
        f_ = f7 + k * 22
        for ff, v in [(f_ - 1, 0), (f_, 60), (f_ + 3, 0)]:
            fe.default_value = v
            fe.keyframe_insert("default_value", frame=ff)

    # 폴란드군 병사 (브로디 철모) — 곰 둘레
    sold = []
    for k, (x, y, ps) in enumerate([(-1.6, -1.0, "stand"), (1.5, -0.6, "carry"), (-2.4, 1.2, "carry"), (2.4, 1.6, "stand")]):
        s_ = Hm.human(f"Pole{k}", "pl", loc=(x, y, gz(x, y)), coat=False, skin=(0.8, 0.6, 0.47))
        Hm.pose(s_, ps, 1)
        sold.append(s_)
    W = bear("Wojtek", (0, 3.2, gz(0, 3.2)), fur=fur, muzzle=muzzle, black=black, crate=True, wood=wood)
    f0 = 1
    bear_walk(W, ((0, 3.2, 0), (0, 1.0, 0)), f0, C.end(0) + 10, gz=gz)
    bear_still(W, C.start(1))
    for o in W["crate_parts"]:  # 2~6문장에는 상자 없이 서 있음
        M.hide_from(o, C.start(2))
        M.hide_until(o, f7)
    f8 = C.start(8)
    key(W["root"], "location", [(f7 - 1, V((0, 1.0, gz(0, 1))))])
    bear_walk(W, ((0.5, 9.0, 0), (1.6, -5.0, 0)), f7, C.end(9) + 10, gz=gz)
    # 네 명이 드는 상자 (비교) — 곰 옆
    four = []
    cx, cy = -3.6, -2.0
    big = box("FourCrate", (cx, cy, gz(cx, cy) + 0.9), (0.66, 0.36, 0.34), wood)
    for k, (dx, dy) in enumerate([(-0.55, -0.4), (0.55, -0.4), (-0.55, 0.4), (0.55, 0.4)]):
        s_ = Hm.human(f"Four{k}", "pl", loc=(cx + dx, cy + dy, gz(cx + dx, cy + dy)), coat=False, lod=1,
                      rot_z=0 if dy < 0 else math.pi)
        Hm.pose(s_, "carry", 1)
        four.append(s_)
    for o in [big] + four:
        M.hide_until(o, f8)
        M.hide_from(o, C.start(10))

    # ==== I: 1942 이란 — 새끼곰을 안은 병사 ====
    box("Sand", (IX, 0, -0.05), (60, 60, 0.1), tex_mat("Desert", (0.62, 0.48, 0.3), (0.75, 0.6, 0.4), scale=1.0, bump=0.3))
    canvas = lib.mat("Tent", (0.55, 0.5, 0.36), rough=0.9)
    for k in range(5):
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=2.2, depth=2.4, location=(IX - 8 + k * 4.0, 9 + (k % 2) * 2, 1.2))
        t_ = bpy.context.object
        t_.rotation_euler.z = math.pi / 4
        t_.data.materials.append(canvas)
    keeper = Hm.human("Keeper", "pl", loc=(IX, 0, 0), coat=False, skin=(0.8, 0.6, 0.47))
    Hm.pose(keeper, "carry", 1)
    cub = bear("Cub", (IX, -0.32, 0.72), size=0.36, fur=fur, muzzle=muzzle, black=black)

    # ==== S: 항구 — 배·트랩·막는 장교·동물 금지 표지 ====
    box("Quay", (SX, 0, -0.1), (40, 30, 0.2), tex_mat("Quay", (0.35, 0.34, 0.32), (0.45, 0.44, 0.4), scale=2.0, bump=0.3))
    hullm = lib.mat("ShipHull", (0.12, 0.14, 0.16), rough=0.5)
    box("ShipHull", (SX, 9, 5), (40, 6, 10), hullm)
    for k in range(10):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.3, depth=0.1, location=(SX - 15 + k * 3.3, 5.95, 7))
        ph = bpy.context.object
        ph.rotation_euler.x = math.pi / 2
        ph.data.materials.append(lib.mat("Porthole", (0.8, 0.7, 0.4), rough=0.3, metal=0.8))
    gang = box("Gangway", (SX + 1, 3.3, 2.3), (1.4, 6.0, 0.12), wood)
    gang.rotation_euler.x = math.radians(38)
    officer = Hm.human("Officer", "drv", loc=(SX + 1.0, -0.6, 0), coat=True, cloth=(0.08, 0.1, 0.2), skin=(0.82, 0.62, 0.5))
    f4 = C.start(4)
    Hm.pose(officer, "stand", 1)
    Hm.pose(officer, "hand_out", f4 + 6)
    sign = empty("Sign", (SX - 2.2, -0.8, 0))
    box("SignPost", (0, 0, 0.6), (0.08, 0.08, 1.2), wood).parent = sign
    box("SignBoard", (0, -0.05, 1.35), (0.8, 0.04, 0.6), lib.mat("SignWhite", (0.92, 0.9, 0.85))).parent = sign
    pawc = lib.mat("PawInk", (0.1, 0.08, 0.07))
    for k, (x, z, r) in enumerate([(0, 1.3, 0.11), (-0.12, 1.47, 0.045), (-0.04, 1.51, 0.045), (0.05, 1.51, 0.045), (0.13, 1.47, 0.045)]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r, depth=0.01, location=(x, -0.075, z))
        pw = bpy.context.object
        pw.rotation_euler.x = math.pi / 2
        pw.data.materials.append(pawc)
        pw.parent = sign
    redx = M.emit_mat("NoRed", (0.9, 0.05, 0.04), 1.5)
    for ang in (40, -40):
        xx = box(f"NoX{ang}", (0, -0.085, 1.38), (0.62, 0.012, 0.05), redx)
        xx.rotation_euler.y = math.radians(ang)
        xx.parent = sign
    for k in range(3):
        s_ = Hm.human(f"Dock{k}", "pl", loc=(SX - 1.2 + k * 0.8, -2.6 - (k % 2) * 0.4, 0), coat=False, lod=1)
        Hm.pose(s_, "stand", 1)
    WS = bear("WojtekShip", (SX - 0.3, -2.0, 0), fur=fur, muzzle=muzzle, black=black)
    f6b = C.word(6, "받은")
    bear_still(WS, 1)
    bear_walk(WS, ((SX + 1.0, -1.0, 0.0), (SX + 1.0, 4.0, 3.9)), f6b, C.end(6) + 10)
    WS["root"].rotation_euler.z = 0.0

    # ==== P: 책상 — 봉급 장부와 도장 ====
    box("PDesk", (PX, 0, -0.02), (1.2, 1.0, 0.04), tex_mat("PDesk", (0.2, 0.1, 0.05), (0.33, 0.19, 0.1), scale=6, axis="X"))
    book_m = lib.mat("PayBook", (0.4, 0.33, 0.22), rough=0.7)
    page_m = lib.mat("PayPage", (0.92, 0.9, 0.82), rough=0.8)
    ink = lib.mat("Ink2", (0.05, 0.05, 0.08), rough=0.6)
    box("BookCover", (PX, 0, 0.004), (0.32, 0.22, 0.008), book_m)
    box("BookPage", (PX + 0.003, 0, 0.01), (0.3, 0.2, 0.004), page_m)
    box("BookSpine", (PX, 0, 0.013), (0.004, 0.2, 0.004), book_m)
    text_obj("BookName", "WOJTEK", (PX + 0.08, 0.05, 0.013), 0.032, ink, rot=(0, 0, 0))
    text_obj("BookRank", "SZEREGOWIEC", (PX + 0.08, 0.0, 0.013), 0.017, ink, rot=(0, 0, 0))
    for k in range(5):
        box(f"BookLine{k}", (PX - 0.075, 0.06 - k * 0.025, 0.0125), (0.11, 0.003, 0.001), ink)
    stamp_m = M.emit_mat("StampRed", (0.85, 0.08, 0.06), 0.6)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.035, minor_radius=0.004, location=(PX + 0.1, -0.05, 0.013))
    ring = bpy.context.object
    ring.name = "StampMark"
    ring.scale.z = 0.2
    ring.data.materials.append(stamp_m)
    f5s = C.word(5, "입대시켰습니다")
    M.hide_until(ring, f5s + 4)
    stamper = empty("Stamper", (PX + 0.1, -0.05, 0.35))
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.04, depth=0.03, location=(0, 0, 0))
    bpy.context.object.data.materials.append(lib.mat("Rubber", (0.15, 0.05, 0.04)))
    bpy.context.object.parent = stamper
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.022, depth=0.12, location=(0, 0, 0.08))
    bpy.context.object.data.materials.append(lib.mat("StampWood", (0.35, 0.2, 0.1)))
    bpy.context.object.parent = stamper
    key(stamper, "location", [(f5s - 8, V((PX + 0.1, -0.05, 0.35))), (f5s + 3, V((PX + 0.1, -0.05, 0.03))),
                              (f5s + 12, V((PX + 0.1, -0.05, 0.35)))])
    pl_ = lib.area((PX - 0.4, -0.8, 1.2), (0, 0, 0), energy=0, size=1.0, color=(1.0, 0.92, 0.8))
    pl_.data.energy = 140
    pl_.rotation_euler = (V((PX, 0, 0)) - pl_.location).to_track_quat("-Z", "Y").to_euler()

    # ==== E: 부대 마크 (포탄을 든 곰) + 상병 계급장 ====
    box("EPlaque", (EX, 0.05, 1.0), (1.6, 0.06, 2.0), lib.mat("Navy", (0.04, 0.06, 0.14), rough=0.5))
    gold = M.emit_mat("BadgeGold", (1.0, 0.75, 0.2), 1.2)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.55, minor_radius=0.03, location=(EX, -0.02, 1.25))
    rg = bpy.context.object
    rg.rotation_euler.x = math.pi / 2
    rg.data.materials.append(gold)
    EB = bear("Badge", (EX, -0.05, 0.78), size=0.55, fur=gold, muzzle=gold, black=gold)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.07, depth=0.42, location=(EX, -0.33, 1.42))
    sh_ = bpy.context.object
    sh_.name = "BadgeShell"
    sh_.rotation_euler.x = math.radians(20)
    sh_.data.materials.append(gold)
    f10c = C.word(10, "상병으로")
    for k in range(2):  # 상병 계급장 (두 줄 V)
        for sx in (-1, 1):
            ch = box(f"Chev{k}{sx}", (EX + sx * 0.12 + 0.55, -0.04, 0.28 + k * 0.12), (0.28, 0.02, 0.05), gold)
            ch.rotation_euler.y = math.radians(-32 * sx)
            M.hide_until(ch, f10c + k * 4)
    el = lib.area((EX - 0.6, -2.5, 2.2), (0, 0, 0), energy=0, size=2.0, color=(1.0, 0.95, 0.85))
    el.data.energy = 600
    el.rotation_euler = (V((EX, 0, 1)) - el.location).to_track_quat("-Z", "Y").to_euler()

    # ==== Z: 에든버러 동물원 — 돌담·쇠창살·늙은 전우 ====
    box("ZooGround", (ZX, 0, -0.05), (40, 40, 0.1), tex_mat("ZooGrass", (0.15, 0.24, 0.1), (0.24, 0.32, 0.14), scale=3, bump=0.3))
    zstone = tex_mat("ZooStone", (0.35, 0.35, 0.33), (0.5, 0.5, 0.47), scale=4, bump=0.5)
    box("ZooWall", (ZX, 5.5, 1.5), (14, 0.6, 3.0), zstone)
    box("ZooRock", (ZX - 1.5, 2.8, 0.3), (2.0, 1.6, 0.6), zstone)
    iron = lib.mat("Iron", (0.06, 0.06, 0.07), rough=0.4, metal=0.7)
    for k in range(30):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.025, depth=2.4, location=(ZX - 6 + k * 0.42, -1.0, 1.2))
        bpy.context.object.data.materials.append(iron)
    box("ZooRail", (ZX, -1.0, 2.35), (12.6, 0.05, 0.05), iron)
    WZ = bear("WojtekZoo", (ZX + 0.6, 0.6, 0), fur=fur, muzzle=muzzle, black=black)
    WZ["root"].rotation_euler.z = math.radians(-15)
    bear_still(WZ, 1)
    WZ["head"].rotation_euler.x = 0
    WZ["head"].keyframe_insert("rotation_euler", frame=1)
    f12p = C.word(12, "폴란드어로")
    WZ["head"].keyframe_insert("rotation_euler", frame=f12p - 6)
    WZ["head"].rotation_euler.x = math.radians(-18)  # 고개를 듦
    WZ["head"].keyframe_insert("rotation_euler", frame=f12p + 4)
    vets = []
    for k in range(2):
        v = Hm.human(f"Vet{k}", "civ", loc=(ZX - 0.6 + k * 1.2, -2.6, 0), rot_z=math.pi + math.radians(15 - 30 * k), coat=True,
                     cloth=[(0.3, 0.3, 0.32), (0.25, 0.2, 0.15)][k], hair=(0.6, 0.6, 0.6), skin=(0.82, 0.64, 0.55))
        Hm.pose(v, "stand", 1)
        Hm.pose(v, "wave" if k == 0 else "hand_out", f12p)
        vets.append(v)

    # ==== 컷 ====
    T = Cutter(frames)
    T.add(1, (0.4, -2.4, 1.0), (0.0, 2.5, 1.45), lens=30, push=0.12)                                    # 훅: 상자 들고 다가오는 곰
    T.add(C.word(0, "곰이라면"), (0.15, -0.9, 1.75), (0.0, 1.2, 1.55), lens=40, push=0.06, fstop=4)        # 곰 얼굴과 상자
    T.add(C.start(1), (-16, -26, 12), (0, 60, 18), lens=28, push=0.05)                                    # 산비탈과 수도원 폐허
    T.add(C.start(2), (0.6, -6.5, 1.8), (0, 0.5, 1.2), lens=30, push=0.06)                                # 병사들 사이의 곰
    T.add(C.word(2, "곰"), (0.2, -1.6, 1.6), (0, 1.0, 1.4), lens=40, push=0.05, fstop=4)
    T.add(C.start(3), (IX + 0.3, -2.6, 1.5), (IX, 0, 1.3), lens=35, push=0.06)                           # 새끼곰을 안은 병사
    T.add(C.word(3, "새끼곰이었죠"), (IX + 0.05, -1.05, 1.25), (IX, -0.4, 1.25), lens=45, push=0.05, fstop=3)
    T.add(f4, (SX - 3.5, -9, 2.6), (SX - 0.5, 1, 1.5), lens=28, push=0.05)                                     # 항구: 막는 장교
    T.add(C.word(4, "태울"), (SX - 2.1, -1.9, 1.35), (SX - 2.2, -0.8, 1.38), lens=40, push=0.05)          # 동물 금지 표지
    T.add(C.start(5), (PX + 0.25, -0.55, 0.6), (PX, 0, 0.0), lens=35, push=0.08, fstop=4)                 # 봉급 장부
    T.add(f5s - 10, (PX + 0.32, -0.3, 0.24), (PX + 0.1, -0.05, 0.03), lens=45, push=0.05, fstop=3)        # 쾅! 도장
    T.add(C.start(6), (PX + 0.12, -0.2, 0.22), (PX + 0.08, 0.03, 0.01), lens=50, push=0.05, fstop=3)       # 'WOJTEK'
    T.add(f6b, (SX + 3.5, -5.5, 2.0), (SX + 1.0, 1.0, 2.0), lens=30, push=0.06)                          # 트랩을 오르는 곰
    T.add(f7, (1.2, -10.5, 1.6), (0.5, 4.0, 1.6), lens=30, push=0.06)                                    # 포성 속 상자 나르기
    T.add(C.word(7, "포탄"), (0.9, 1.6, 1.4), (0.5, 6.0, 1.15), lens=40, push=0.05, fstop=4)               # 앞발로 든 상자 클로즈업
    T.add(C.start(8), (-1.8, -9.5, 1.8), (-2.2, -2.0, 1.1), lens=28, push=0.05)                          # 네 명 vs 곰 하나
    T.add(C.word(8, "두"), (1.6, -6.8, 0.35), (1.2, -2.0, 0.5), lens=32, push=0.06)                       # 두 발로 걷는 발
    T.add(C.start(9), (2.6, -8.6, 1.3), (1.4, -3.5, 1.3), lens=32, push=0.06)
    T.add(C.start(10), (EX, -3.0, 1.1), (EX, 0, 1.05), lens=32, push=0.06)                               # 부대 마크
    T.add(C.word(10, "부대"), (EX - 0.05, -1.5, 1.2), (EX, 0, 1.12), lens=45, push=0.05)
    T.add(C.start(11), (ZX - 5, -9, 3.2), (ZX, 1.5, 1.0), lens=30, push=0.05)                            # 동물원
    T.add(C.word(11, "에든버러"), (ZX + 1.4, -0.75, 1.5), (ZX + 0.5, 0.8, 1.4), lens=35, push=0.05)
    T.add(C.start(12), (ZX + 1.6, 0.0, 1.6), (ZX, -2.6, 1.45), lens=32, push=0.05)                        # 철창 너머 늙은 전우(앞모습)
    T.add(f12p, (ZX - 0.3, -0.75, 1.3), (ZX + 0.6, 0.6, 1.55), lens=35, push=0.06, fstop=4)              # 고개 든 곰
    T.add(C.start(13), (ZX + 1.2, -0.7, 1.5), (ZX + 0.6, 0.6, 1.4), lens=32, push=0.08)
    T.build()

    sc["checks"] = json.dumps([
        [12, ["WojtekHead", "WojtekCrate"]], [C.word(0, "곰이라면") + 4, ["WojtekNose"]], [C.start(1) + 10, ["MonteCassino"]],
        [C.start(2) + 8, ["WojtekHead", "Pole1Head"]], [C.start(3) + 8, ["KeeperHead", "CubHead"]],
        [f4 + 10, ["OfficerHead", "SignBoard"]], [C.word(4, "태울") + 4, ["SignBoard"]], [C.start(5) + 6, ["BookPage"]],
[f6b + 12, ["WojtekShipHead"]], [f7 + 20, ["WojtekHead"]],
        [C.start(8) + 8, ["FourCrate", "WojtekHead"]], [C.start(10) + 8, ["BadgeBelly", "EPlaque"]],
        [C.start(11) + 8, ["WojtekZooHead"]], [C.start(12) + 8, ["Vet0Head", "Vet1Head"]], [f12p + 6, ["WojtekZooHead"]]])
    return 1, frames


SHOTS12 = {"ep12_wojtek": ep12_wojtek}
