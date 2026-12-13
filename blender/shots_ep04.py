"""4편 셰르 아미 — 아르곤 숲 지형 한 장면(ep04_argonne). 1단위 = 1km(높이는 3배 과장).

설명 원칙 (장면 설계 표준):
- 포위망 고리·독일군 진지 = ②위치 / 아군 포병 궤적·조준점 = ③원인(위치 착오 → 아군 포격)
- 병사 점 554개 → 끝에 194개만 밝게 = ①수치 비교 / 비둘기 비행 경로·비둘기집 = ②경로·거리
- 모든 등장은 대사 낱말 프레임(cues), 카메라는 한 방향(yaw)에서 이어서 이동
- 비둘기는 늘 카메라 쪽(남쪽)으로 날아 앞모습이 보이게
"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Vector

import lib
import lib_map as M
from shots_ep03 import Cues, _cam_station

POCKET = Vector((0.0, 0.45, 0.0))     # 샤를보 협곡 북쪽 비탈 (포위된 대대)
ARTY = Vector((-3.5, -9.5, 0.0))      # 아군 포병 (설명용 위치)
LOFT = Vector((20.0, -34.0, 0.0))     # 랑퐁 비둘기집 (약 40km — 모식 배치)
LINES = Vector((1.5, -5.5, 0.0))      # 아군 전선 (구조대 출발)
X0, X1, Y0, Y1 = -40.0, 60.0, -75.0, 40.0


def height(x, y):
    """지형 높이(km×3). 협곡은 y≈0을 따라 동서로, 대대는 북쪽 비탈"""
    h = 0.32 * math.sin(0.55 * x + 0.4) * math.cos(0.45 * y + 0.2) + 0.16 * math.sin(1.3 * x + 0.9 * y)
    h += 0.07 * math.sin(3.1 * x - 2.3 * y) + 0.55
    h -= 0.5 * math.exp(-(y ** 2) / 0.5) * math.exp(-(x ** 2) / 60.0)
    return h


def on_ground(p, lift=0.0):
    return Vector((p.x, p.y, height(p.x, p.y) + lift))


def terrain():
    me = bpy.data.meshes.new("Terrain")
    bm = bmesh.new()
    nx, ny = 330, 380
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = X0 + (X1 - X0) * i / nx
            y = Y0 + (Y1 - Y0) * j / ny
            row.append(bm.verts.new((x, y, height(x, y))))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("Terrain", me)
    bpy.context.collection.objects.link(o)
    for f in me.polygons:
        f.use_smooth = True
    m = bpy.data.materials.new("TerrainMat")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.95
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.09, 0.12, 0.06, 1)
    ramp.color_ramp.elements[1].color = (0.24, 0.19, 0.1, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    o.data.materials.append(m)
    # 숲(아르곤): 대대 주변만 빽빽 — '길을 잃고 보이지 않는 숲'을 설명
    vg = o.vertex_groups.new(name="forest")
    for v in me.vertices:
        r2 = (v.co.x - 0.5) ** 2 / 40 + (v.co.y + 1.0) ** 2 / 25
        w = math.exp(-r2)
        if abs(v.co.x - POCKET.x) < 0.8 and abs(v.co.y - POCKET.y) < 0.35:
            w = 0.0  # 대대 자리는 비워 병사 점이 보이게
        vg.add([v.index], w, "REPLACE")
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.07, depth=0.24, location=(0, 0, -50))
    tree = bpy.context.object
    tree.name = "TreeProto"
    tree.data.materials.append(lib.mat("Pine", (0.06, 0.16, 0.06), rough=0.9))
    ps = o.modifiers.new("trees", "PARTICLE_SYSTEM").particle_system
    st = ps.settings
    st.type = "HAIR"
    st.count = 26000
    st.hair_length = 1.0
    st.render_type = "OBJECT"
    st.instance_object = tree
    st.particle_size = 1.0
    st.size_random = 0.5
    st.use_rotation_instance = True
    st.use_advanced_hair = True
    st.rotation_mode = "NONE"
    ps.vertex_group_density = "forest"
    ps.seed = 4
    tree.hide_render = True
    return o


def ring(center, rx, ry, name, mat_, width=0.012, n=96, lift=0.04):
    """지형을 따라가는 타원 고리 (포위망)"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    sp = cu.splines.new("POLY")
    sp.points.add(n)
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        x, y = center.x + rx * math.cos(a), center.y + ry * math.sin(a)
        sp.points[i].co = (x, y, height(x, y) + lift, 1)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat_)
    return o


def ground_path(pts, name, mat_, width=0.02, lift=0.05, n=80):
    """지형 위를 따라가는 경로 (구조대)"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    sp = cu.splines.new("POLY")
    sp.points.add(n - 1)
    for i in range(n):
        t = i / (n - 1) * (len(pts) - 1)
        k = min(int(t), len(pts) - 2)
        p = pts[k].lerp(pts[k + 1], t - k)
        sp.points[i].co = (p.x, p.y, height(p.x, p.y) + lift, 1)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat_)
    return o


def soldiers(rnd):
    """병사 554명 = 점 554개 (194개는 생존 묶음, 360개는 나머지)"""
    pts = []
    while len(pts) < 554:
        x, y = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
        if x * x + y * y <= 1:
            pts.append(Vector((POCKET.x + 0.55 * x, POCKET.y + 0.2 * y, 0)))
    rnd.shuffle(pts)
    groups = {"Survivors": pts[:194], "Others": pts[194:]}
    objs = {}
    for name, ps in groups.items():
        bm = bmesh.new()
        for p in ps:
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.013,
                                       matrix=__import__("mathutils").Matrix.Translation(on_ground(p, 0.016)))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        objs[name] = o
    return objs


def pigeon(name, scale=1.0):
    """비둘기 (부리 = -Y, 날갯짓 4프레임 주기). 머리 쪽이 카메라를 보게 남쪽으로 난다"""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    grey = lib.mat(name + "Body", (0.42, 0.45, 0.52), rough=0.6)
    dark = lib.mat(name + "Wing", (0.2, 0.22, 0.27), rough=0.6)
    parts = []
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, location=(0, 0, 0))
    b = bpy.context.object
    b.scale = (0.75, 1.25, 0.75)
    parts.append((b, grey))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.017, location=(0, -0.038, 0.016))
    parts.append((bpy.context.object, grey))
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.006, depth=0.014, location=(0, -0.057, 0.014),
                                    rotation=(math.radians(90), 0, 0))
    parts.append((bpy.context.object, lib.mat(name + "Beak", (0.85, 0.6, 0.2))))
    for sx in (-1, 1):  # 눈 — 앞모습이 읽히게
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0035, location=(sx * 0.009, -0.05, 0.022))
        parts.append((bpy.context.object, lib.mat(name + "Eye", (0.9, 0.35, 0.1), emit=(0.9, 0.35, 0.1), emit_strength=2)))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.045, 0.004))
    t = bpy.context.object
    t.scale = (0.03, 0.03, 0.004)
    parts.append((t, dark))
    for o, m_ in parts:
        o.data.materials.append(m_)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_smooth()
        o.parent = root
    wings = []
    for sx in (-1, 1):
        hinge = bpy.data.objects.new(f"{name}Hinge{sx}", None)
        bpy.context.collection.objects.link(hinge)
        hinge.parent = root
        hinge.location = (sx * 0.018, 0, 0.01)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
        w = bpy.context.object
        w.scale = (0.07, 0.035, 0.003)
        w.location = (sx * 0.035, 0.004, 0)
        w.data.materials.append(dark)
        w.parent = hinge
        for f, a in [(1, 35), (3, -25), (5, 35)]:
            hinge.rotation_euler = (0, sx * math.radians(a) * -1, 0)
            hinge.keyframe_insert("rotation_euler", frame=f)
        fc = hinge.animation_data.action.fcurves
        for c in fc:
            c.modifiers.new("CYCLES")
        wings.append(hinge)
    # 쪽지 통 (다리에 매단 알루미늄 통) — 7번 문장에서 빛남
    cap_m = lib.mat(name + "Capsule", (0.8, 0.82, 0.85), metal=0.8, emit=(1.0, 0.85, 0.3), emit_strength=0.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.005, depth=0.016, location=(0.008, 0.012, -0.024))
    c = bpy.context.object
    c.name = name + "Capsule"
    c.data.materials.append(cap_m)
    c.parent = root
    root.scale = (scale,) * 3
    return root, cap_m


def heading_to(d):
    """부리(-Y)가 방향 d를 보게 하는 z 회전"""
    return math.atan2(d.x, -d.y)


def ep04_argonne(frames=1500, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep04-cherami", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    rnd = random.Random(7)
    lib.world((0.03, 0.045, 0.08), 1.4)
    terrain()
    pk = on_ground(POCKET)

    # ---- 조명: 황혼 숲(차가움) → 포격(붉은 섬광) → 비행(차가움) → 구조·여운(따뜻한 새벽) ----
    key = lib.sun(rot=(math.radians(62), 0, math.radians(-35)), energy=3.0, color=(0.7, 0.8, 1.0), angle=6)
    for f, (e, col) in [(1, (3.0, (0.7, 0.8, 1.0))), (C.start(11), (3.0, (0.7, 0.8, 1.0))),
                        (C.start(11) + 20, (5.0, (1.0, 0.8, 0.55))), (frames, (5.0, (1.0, 0.8, 0.55)))]:
        key.data.energy = e
        key.data.color = col
        key.data.keyframe_insert("energy", frame=f)
        key.data.keyframe_insert("color", frame=f)

    # ---- ① 병사 554명 (점) — '포위' 순간 554까지 늘어나는 카운터와 함께 등장 ----
    sol = soldiers(rnd)
    sm_live = M.emit_mat("Live", (0.35, 0.65, 1.0), 2.0)
    sm_oth = M.emit_mat("Others", (0.35, 0.65, 1.0), 2.0)
    sol["Survivors"].data.materials.append(sm_live)
    sol["Others"].data.materials.append(sm_oth)
    f554 = C.word(1, "오백")
    for o in sol.values():
        M.hide_until(o, f554)

    # ---- ② 포위: 독일군 진지(검붉은 상자) 18곳 + 붉은 고리 ----
    ger_m = M.emit_mat("German", (0.9, 0.12, 0.08), 1.6)
    ring_o = ring(POCKET, 1.05, 0.62, "SiegeRing", ger_m, width=0.016)
    fpo = C.word(1, "포위")
    M.draw_on(ring_o, fpo - 6, fpo + 14)
    nests = []
    for i in range(18):
        a = 2 * math.pi * i / 18 + 0.1
        p = Vector((POCKET.x + 1.05 * math.cos(a), POCKET.y + 0.62 * math.sin(a), 0))
        bpy.ops.mesh.primitive_cube_add(size=0.05, location=on_ground(p, 0.025))
        n = bpy.context.object
        n.name = f"Nest{i}"
        n.data.materials.append(ger_m)
        M.pop_in(n, fpo - 6 + i)
        nests.append(n)

    # ---- ③ 원인→결과: 아군 포병이 대대 자리를 적으로 알고 조준 → 포탄이 대대 위로 ----
    us_m = M.emit_mat("USArty", (0.35, 0.65, 1.0), 3.0)
    arty_pins = []
    for k, off in enumerate([(-0.6, 0), (0.6, 0.3), (0, -0.6)]):
        pp, _ = M.pin(on_ground(ARTY + Vector((*off, 0))), 0.5, (0.35, 0.65, 1.0), f"Arty{k}", radius=0.16, glow=3)
        pp.location.z = height(pp.location.x, pp.location.y) - 0.25
        M.pop_in(pp, C.word(2, "아군") - 4 + k * 2)
        arty_pins.append(pp)
    shell_m = M.emit_mat("FriendlyShell", (1.0, 0.45, 0.15), 5.0)
    blast_m = M.emit_mat("Blast", (1.0, 0.35, 0.1), 12.0)
    fsh = C.word(2, "포탄")
    shells, blasts = [], []
    for k in range(6):
        a0 = on_ground(ARTY + Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.3), 0)), 0.3)
        tgt = POCKET + Vector((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.14, 0.14), 0))
        a1 = on_ground(tgt, 0.02)
        s = M.arc(a0, a1, 3.2, f"Shell{k}", shell_m, width=0.035)
        f0 = fsh + k * 7
        M.draw_on(s, f0, f0 + 16)
        M.hide_from(s, C.end(3) + 4)
        shells.append(s)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=a1)
        b = bpy.context.object
        b.name = f"Blast{k}"
        b.data.materials.append(blast_m)
        b.scale = (0.001,) * 3
        b.keyframe_insert("scale", frame=f0 + 15)
        b.scale = (1.4,) * 3
        b.keyframe_insert("scale", frame=f0 + 18)
        b.scale = (0.001,) * 3
        b.keyframe_insert("scale", frame=f0 + 30)
        blasts.append(b)
    lib.flashes([on_ground(POCKET, 0.4)] * 6, [fsh + k * 7 + 16 for k in range(6)], energy=6000, color=(1.0, 0.45, 0.2), dur=5)
    # 조준점: 아군 포병이 '적'이라고 믿은 곳 = 바로 대대 자리
    aim_m = M.emit_mat("AimMark", (1.0, 0.25, 0.15), 6.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.32, minor_radius=0.012, location=on_ground(POCKET, 0.6))
    cross = bpy.context.object
    cross.name = "AimMark"
    cross.data.materials.append(aim_m)
    for rot in (0, math.pi / 2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=on_ground(POCKET, 0.6), rotation=(0, 0, rot))
        bar = bpy.context.object
        bar.scale = (0.8, 0.012, 0.012)
        bar.data.materials.append(aim_m)
        bar.parent = cross
        bar.location = (0, 0, 0)
    fwr = C.word(3, "위치")
    M.pop_in(cross, fwr)
    M.hide_from(cross, C.start(4) + 4)

    # ---- 비둘기 세 마리: 앞의 두 마리는 떨어짐, 셰르 아미만 남쪽으로 ----
    birds = []
    for k in range(2):
        b, _ = pigeon(f"Pigeon{k}", 3.0)
        start = on_ground(POCKET + Vector((-0.25 + 0.5 * k, 0, 0)), 0.04)
        b.location = start
        b.rotation_euler = (0, 0, heading_to(Vector((0.3 - 0.6 * k, -1, 0))))
        f0 = C.word(5, "먼저") + k * 6
        fd = C.word(5, "떨어") + k * 4
        M.hide_until(b, f0)
        b.keyframe_insert("location", frame=f0)
        b.location = start + Vector((0.2 - 0.4 * k, -0.25, 0.5))
        b.keyframe_insert("location", frame=fd)
        b.location = on_ground(start + Vector((0.3 - 0.6 * k, -0.35, 0)), 0.02)
        b.rotation_euler.x = 0
        b.keyframe_insert("rotation_euler", frame=fd)
        b.rotation_euler.x = math.radians(-70)
        b.keyframe_insert("rotation_euler", frame=fd + 10)
        b.keyframe_insert("location", frame=fd + 10)
        M.hide_from(b, C.start(6) + 2)
        hit = Vector(start + Vector((0.2 - 0.4 * k, -0.25, 0.5)))
        lib.flashes([hit], [fd], energy=2500, color=(1.0, 0.3, 0.15), dur=3)
        birds.append(b)

    ca, cap_m = pigeon("CherAmi", 3.0)
    p_start = on_ground(POCKET, 0.24)
    ca.location = p_start
    ca.rotation_euler = (0, 0, heading_to(Vector((0, -1, 0))))
    M.hide_until(ca, C.word(4, "비둘기"))
    M.pop_in(ca, C.word(4, "비둘기"))
    fup = C.word(6, "날아")
    hover = p_start + Vector((0, -0.1, 0.45))
    ca.keyframe_insert("location", frame=fup)
    ca.location = hover
    ca.keyframe_insert("location", frame=fup + 24)
    # ① 쪽지 통이 빛남 (정확한 위치 + "포격을 멈춰 달라")
    cin = cap_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    fn = C.word(7, "쪽지")
    cin.keyframe_insert("default_value", frame=fn)
    cin.default_value = 18.0
    cin.keyframe_insert("default_value", frame=fn + 6)
    # ③ 총알: 붉은 섬광 + 비틀거림 (그래도 날아감)
    fhit = C.word(9, "총알")
    ca.keyframe_insert("location", frame=fhit)
    ca.keyframe_insert("rotation_euler", frame=fhit)
    ca.location = hover + Vector((0.03, 0, -0.04))
    ca.rotation_euler = (math.radians(25), math.radians(-30), ca.rotation_euler.z)
    ca.keyframe_insert("location", frame=fhit + 6)
    ca.keyframe_insert("rotation_euler", frame=fhit + 6)
    ca.location = hover
    ca.rotation_euler = (0, 0, heading_to(Vector((0, -1, 0))))
    ca.keyframe_insert("location", frame=C.end(9) - 4)
    ca.keyframe_insert("rotation_euler", frame=C.end(9) - 4)
    hit_m = M.emit_mat("Hit", (1.0, 0.12, 0.08), 14.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, location=hover + Vector((0.06, -0.02, -0.01)))
    hb = bpy.context.object
    hb.name = "HitFlash"
    hb.data.materials.append(hit_m)
    hb.scale = (0.001,) * 3
    hb.keyframe_insert("scale", frame=fhit)
    hb.scale = (1.6,) * 3
    hb.keyframe_insert("scale", frame=fhit + 3)
    hb.scale = (0.001,) * 3
    hb.keyframe_insert("scale", frame=fhit + 12)
    lib.flashes([hover], [fhit], energy=1500, color=(1.0, 0.25, 0.15), dur=4)

    # ---- ② 40km 비행: 대대 → 랑퐁 비둘기집 (금색 경로, 비둘기는 카메라 쪽으로) ----
    loft, loft_m = M.pin(on_ground(LOFT), 3.5, (1.0, 0.78, 0.2), "Loft", radius=0.9, glow=3)
    loft.location.z = height(LOFT.x, LOFT.y) - 0.25
    M.pop_in(loft, C.word(10, "비둘기집") - 4)
    gold = M.emit_mat("Flight", (1.0, 0.75, 0.25), 5.0)
    mid = (pk + on_ground(LOFT)) / 2
    fl_pts = [hover, Vector((4.0, -9.0, 1.6)), Vector((11.0, -20.0, 2.0)), on_ground(LOFT, 2.6)]
    cu = bpy.data.curves.new("FlightPath", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.05
    spl = cu.splines.new("POLY")
    N = 90
    spl.points.add(N - 1)
    path = []
    for i in range(N):  # 3차 베지어 곡선
        t = i / (N - 1)
        p0, p1, p2, p3 = fl_pts
        p = ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * t * t * p2 + (t ** 3) * p3
        spl.points[i].co = (*p, 1)
        path.append(p)
    fpath = bpy.data.objects.new("FlightPath", cu)
    bpy.context.collection.objects.link(fpath)
    cu.materials.append(gold)
    f10a, f10b = C.start(10) + 4, C.end(10) - 14  # 카메라가 다음 자리로 떠나기 전에 도착
    M.draw_on(fpath, f10a, f10b)
    for i in range(0, N, 6):  # 비둘기가 경로 끝을 따라감 (크기는 넓은 화면에서도 보이게 키움)
        fr = f10a + int((f10b - f10a) * i / (N - 1))
        ca.location = path[i]
        d = path[min(i + 3, N - 1)] - path[max(i - 3, 0)]
        ca.rotation_euler = (0, 0, heading_to(d))
        ca.keyframe_insert("location", frame=fr)
        ca.keyframe_insert("rotation_euler", frame=fr)
    ca.location = path[-1]
    ca.keyframe_insert("location", frame=f10b)
    for f, s in [(f10a, 3.0), (f10a + 20, 12.0), (f10b, 12.0)]:
        ca.scale = (s,) * 3
        ca.keyframe_insert("scale", frame=f)
    # 도착 후 내려앉음
    ca.location = on_ground(LOFT + Vector((2.2, 0.0, 0)), 2.6)
    ca.keyframe_insert("location", frame=f10b + 12)

    # ---- ③ 구조: 아군 전선 → 대대 (초록 경로, 쪽지 속 위치 덕분) ----
    green = M.emit_mat("Rescue", (0.25, 1.0, 0.45), 4.0)
    rescue = ground_path([LINES, Vector((1.2, -3.0, 0)), Vector((0.6, -1.2, 0)), POCKET + Vector((0, -0.25, 0))],
                         "Rescue", green, width=0.014)
    fr0 = C.word(11, "구조대")
    M.draw_on(rescue, fr0, fr0 + 24)
    M.fade(ring_o, ger_m, fr0, 0.15)  # 포위망은 흐려짐
    M.hide_from(fpath, C.start(11))  # 가까이서는 비행 경로가 화면을 가리므로 잠시 숨김
    M.hide_until(fpath, C.start(13))

    # ---- ① 554 → 194: 생존자만 밝게, 나머지는 어둡게 ----
    f194 = C.word(12, "걸어")
    M.recolor(sm_oth, f194, (0.12, 0.12, 0.14))
    M.fade(sol["Others"], sm_oth, f194, 0.0)
    M.recolor(sm_live, f194, (1.0, 0.85, 0.35))
    M.fade(sol["Survivors"], sm_live, f194, 6.0)
    # 결말: 비둘기 경로만 밝게
    ffin = C.word(13, "비둘기")
    M.fade(fpath, gold, ffin, 12.0)

    # ---- 카메라: 남쪽(한 방향)에서 이어서 이동 ----
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=30)
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.collection.objects.link(aim)
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"

    def look(t, d, pitch, yaw=-12, k=0.16):
        pr, yr = math.radians(pitch), math.radians(yaw)
        h = d * math.cos(pr)
        cam_p = t + Vector((-h * math.sin(yr), -h * math.cos(yr), d * math.sin(pr)))
        return (cam_p, t - Vector((0, 0, d * k)))  # 핵심을 화면 위 60%에 (자막 띠 피하기)

    T = 15
    wide_arty = (pk + on_ground(ARTY)) / 2 + Vector((0, 0, 0.6))
    st = [
        (1, *look(pk + Vector((0, -1.0, 0.2)), 9.0, 48), 30),                    # 0 숲 전체
        (C.start(1) + 3, *look(pk + Vector((0, -0.2, 0.1)), 3.6, 44), 32),       # 1 포위 554
        (C.start(2) + 3, *look(wide_arty + Vector((0, -2.5, 0)), 17, 56), 30),                        # 2 아군 포탄
        (C.start(3) + 3, *look(pk + Vector((0, -0.4, 0.4)), 4.6, 42), 30),       # 3 조준점
        (C.start(4) + 3, *look(p_start, 1.1, 24, k=0.06), 34),       # 4 비둘기
        (C.start(5) + 3, *look(pk + Vector((0, -0.2, 0.3)), 2.0, 26), 32),       # 5 떨어짐
        (C.start(6) + 3, *look(hover, 1.0, 12, k=0.05), 34),    # 6 셰르 아미 앞모습
        (C.start(7) + 3, *look(hover, 0.7, 8, k=0.05), 36),    # 7 쪽지 통
        (C.start(8) + 3, *look(hover, 0.8, 8, k=0.05), 36),
        (C.start(9) + 3, *look(hover, 1.1, 12, k=0.05), 34),     # 9 총알
        (C.start(10) + 3, *look(mid + Vector((4.0, -11.0, 0.5)), 58, 54), 30),        # 10 40km
        (C.start(11) + 3, *look(pk + Vector((0.8, -2.6, 0.1)), 7.5, 50), 30),   # 11 구조대
        (C.start(12) + 3, *look(pk + Vector((0, -0.15, 0.0)), 2.6, 46), 32),    # 12 194명
        (C.start(13) + 3, *look(mid + Vector((1.0, -5.0, 0.3)), 56, 54), 30),        # 13 결말
        (frames, *look(mid + Vector((1.0, -5.0, 0.3)), 62, 56), 30),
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
        [f554 + 10, ["Survivors", "Others"]], [fpo + 16, ["SiegeRing"]],
        [fsh + 40, ["Shell0", "Arty0"]], [fwr + 8, ["AimMark"]],
        [C.word(4, "비둘기") + 8, ["CherAmi"]], [C.word(5, "떨어"), ["Pigeon0", "Pigeon1"]],
        [fup + 24, ["CherAmi"]], [fn + 8, ["CherAmi"]], [fhit + 6, ["CherAmi"]],
        [f10b, ["FlightPath", "Loft"]], [fr0 + 24, ["Rescue"]], [f194 + 10, ["Survivors"]],
        [ffin + 10, ["FlightPath"]]])
    return 1, frames


SHOTS4 = {"ep04_argonne": ep04_argonne}
