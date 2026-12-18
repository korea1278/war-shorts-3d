"""9편 '이프르 염소 가스' (1915. 4. 22) — 화면 표준 v2 첫 편: 한 공간 + 카메라 여러 대(컷), 익스트림 클로즈업. 1단위 = 1m.

구역: 연합군 참호(y=0, 깊이 2m) · 독일군 참호(y=GY) · 단면 모형 XS · 젖은 천과 수통 XM · 천 올 확대 XW
컷은 타임라인 마커로 카메라를 바꿈(낱말 발화 프레임). 문장마다 2컷: 상황 → 지금 말하는 물건 클로즈업
"""
import json
import math
import os
import random

import bpy
from mathutils import Vector, noise

import lib
import lib_human as Hm
import lib_map as M
from shots_ep03 import Cues
from shots_ep08 import at_origin

V = Vector
GY = 40.0       # 독일군 참호 y
XS = 70.0       # 단면 모형
XM = 140.0      # 수통·천 (확대)
XW = 180.0      # 천 올 (더 확대)
D = 2.0         # 참호 깊이
TW = 1.0        # 참호 반폭


# ---------- 재질 ----------
def tex_mat(name, c1, c2, scale=0.6, bump=0.4, axis=None, rough=0.95):
    """노이즈 두 색(axis가 있으면 그 방향 줄무늬 = 판자) — Object 좌표라 늘어나도 무늬 유지"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if axis:
        t = nt.nodes.new("ShaderNodeTexWave")
        t.bands_direction = axis
        t.inputs["Scale"].default_value = scale
        t.inputs["Distortion"].default_value = 1.5
        t.inputs["Detail"].default_value = 3
    else:
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(t.outputs["Fac" if not axis else "Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    nt.links.new(t.outputs["Fac" if not axis else "Color"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


def gas_mat():
    """누런 초록 가스: 가운데는 진하고 가장자리는 투명 (참고 영상처럼 또렷한 덩어리)"""
    m = bpy.data.materials.new("GasMat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    pb = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pb.inputs["Base Color"].default_value = (0.55, 0.62, 0.10, 1)
    pb.inputs["Roughness"].default_value = 1.0
    pb.inputs["Emission Color"].default_value = (0.6, 0.7, 0.12, 1)
    pb.inputs["Emission Strength"].default_value = 0.35
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.85
    nt.links.new(inv.outputs[0], mul.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(pb.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def blob_mesh():
    """울퉁불퉁한 구름 덩어리 하나 (모든 가스 덩어리가 같은 메시를 공유 — 가벼움)"""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0)
    o = bpy.context.object
    for v in o.data.vertices:
        n = noise.noise(v.co * 1.7)
        v.co *= 1.0 + 0.18 * n
    for p in o.data.polygons:
        p.use_smooth = True
    me = o.data
    me.name = "GasBlob"
    bpy.data.objects.remove(o)
    return me


def blob(me, mat_, name, loc, scale, parent=None):
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if not o.data.materials:
        o.data.materials.append(mat_)
    o.location = loc
    o.scale = scale
    o.visible_shadow = False
    o["nobevel"] = 1
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.location = loc
    return e


def box(name, c, s, m_):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object
    o.name = name
    o.scale = s
    o.data.materials.append(m_)
    return o


def key(obj, path, frames_vals, interp=None):
    for f, v in frames_vals:
        setattr(obj, path, v)
        obj.keyframe_insert(path, frame=f)
    if interp and obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp


# ---------- 땅·참호 ----------
def build_field(mud, wall, duck, bag_me, bag_m, y0, x0=-14, x1=14, front=1):
    """참호 하나: 양쪽 흙 덩어리 사이 깊이 D 도랑 + 판자 벽 + 바닥 깔판 + 앞쪽(front 방향) 모래주머니"""
    box(f"Floor{y0}", (0, y0, -D - 1.0), (120, 2 * TW, 2.0), mud)
    for sgn in (-1, 1):  # 판자 벽 (양쪽)
        box(f"Revet{y0}_{sgn}", (0, y0 + sgn * (TW - 0.03), -D / 2), (40, 0.06, D), wall)
    box(f"Duck{y0}", (0, y0, -D + 0.04), (40, 0.7, 0.08), duck)
    yb = y0 + front * (TW + 0.35)
    for r in range(3):  # 모래주머니 3단
        x = x0 + (0.26 if r % 2 else 0)
        while x < x1:
            o = bpy.data.objects.new(f"Bag{y0}_{r}_{x:.1f}", bag_me)
            bpy.context.collection.objects.link(o)
            o.location = (x, yb + random.uniform(-0.05, 0.05), 0.12 + r * 0.21)
            o.rotation_euler.z = random.uniform(-0.08, 0.08)
            x += 0.54
    box(f"Berm{y0}", (0, yb, 0.15), (120, 0.9, 0.3), mud)  # 모래주머니 밖으로 이어지는 낮은 둑


def ground_blocks(mud):
    for name, (ya, yb) in {"G0": (-70, -TW), "G1": (TW, GY - TW), "G2": (GY + TW, 90)}.items():
        box(name, (0, (ya + yb) / 2, -2.0), (120, yb - ya, 4.0), mud)


# ---------- 가스통·밸브 ----------
def cylinder_set(x, steel, brass, hose_m, hero=False):
    """참호 앞벽에 묻은 가스통 + 밸브 손잡이 + 둑 너머로 넘어가는 호스 + 노즐 (노즐은 -Y = 연합군 쪽)"""
    cy, z0 = GY - 0.72, -D
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.12, depth=1.35, location=(x, cy, z0 + 0.68))
    c = bpy.context.object
    c.name = f"Cyl{x:.1f}"
    c.data.materials.append(steel)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(x, cy, z0 + 1.35))
    top = bpy.context.object
    top.scale.z = 0.5
    top.data.materials.append(steel)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.035, depth=0.12, location=(x, cy, z0 + 1.47))
    stem = bpy.context.object
    stem.data.materials.append(brass)
    wheel = empty(f"Wheel{x:.1f}", (x, cy, z0 + 1.55))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.012, location=(0, 0, 0))
    rim = bpy.context.object
    rim.name = f"WheelRim{x:.1f}"
    rim.data.materials.append(brass)
    rim.parent = wheel
    for k in range(4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.008, depth=0.14, location=(0, 0, 0))
        sp = bpy.context.object
        sp.rotation_euler = (math.pi / 2, 0, k * math.pi / 4)
        sp.data.materials.append(brass)
        sp.parent = wheel
    # 호스: 밸브 → 위로 → 둑 너머 → 노즐
    cu = bpy.data.curves.new(f"Hose{x:.1f}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.022 if hero else 0.018
    sp_ = cu.splines.new("BEZIER")
    pts = [(x + 0.05, cy, z0 + 1.45), (x + 0.12, cy - 0.15, -0.1), (x + 0.12, GY - 1.45, 0.7), (x + 0.1, GY - 2.1, 0.32)]
    sp_.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp_.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ho = bpy.data.objects.new(f"Hose{x:.1f}", cu)
    bpy.context.collection.objects.link(ho)
    cu.materials.append(hose_m)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.05, radius2=0.03, depth=0.16, location=(x + 0.1, GY - 2.15, 0.3))
    nz = bpy.context.object
    nz.name = f"Nozzle{x:.1f}"
    nz.rotation_euler.x = math.pi / 2
    nz.data.materials.append(brass)
    return wheel, V((x + 0.1, GY - 2.2, 0.3))


# ---------- 소품 ----------
def canteen(name, loc, felt, metal):
    """1908년형 영국군 수통: 납작한 강낭콩 모양 + 펠트 덮개 + 목·마개"""
    root = empty(name, loc)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 0))
    b = bpy.context.object
    b.name = name + "Body"
    b.scale = (0.1, 0.045, 0.125)
    b.data.materials.append(felt)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.018, depth=0.05, location=(0, 0, 0.14))
    nk = bpy.context.object
    nk.data.materials.append(metal)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.1, minor_radius=0.006, location=(0, 0, 0))
    strap = bpy.context.object
    strap.rotation_euler.x = math.pi / 2
    strap.scale = (1.02, 1.0, 1.26)
    strap.data.materials.append(lib.mat(name + "Strap", (0.32, 0.24, 0.13)))
    for o in (b, nk, strap):
        o.parent = root
    return root


def lungs(loc, pink):
    root = empty("Lungs", loc)
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(sx * 0.15, 0, 0))
        l_ = bpy.context.object
        l_.name = f"Lung{sx}"
        l_.scale = (0.12, 0.08, 0.24)
        l_.data.materials.append(pink)
        bpy.ops.object.shade_smooth()
        l_.parent = root
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.03, depth=0.3, location=(0, 0, 0.32))
    tr = bpy.context.object
    tr.data.materials.append(pink)
    tr.parent = root
    return root


def arrow_down(name, loc, mat_, size=0.6):
    root = empty(name, loc)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.06 * size / 0.6, depth=size, location=(0, 0, size * 0.6))
    a = bpy.context.object
    a.name = name + "Shaft"
    a.data.materials.append(mat_)
    a.parent = root
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.16 * size / 0.6, depth=0.25 * size / 0.6, location=(0, 0, 0.12 * size / 0.6))
    c = bpy.context.object
    c.rotation_euler.x = math.pi
    c.data.materials.append(mat_)
    c.parent = root
    return root


# ---------- 컷 (카메라 여러 대 + 타임라인 마커) ----------
class Cutter:
    def __init__(self, frames):
        self.cuts, self.frames = [], frames

    def add(self, f, loc, tgt, lens=35, push=0.08, fstop=None):
        self.cuts.append((int(f), V(loc), V(tgt), lens, push, fstop))

    def build(self):
        sc = bpy.context.scene
        self.cuts.sort(key=lambda c: c[0])
        kl = bpy.data.lights.new("CutKey", "AREA")
        kl.size = 1.6
        kl.color = (1.0, 0.94, 0.86)
        key_o = bpy.data.objects.new("CutKey", kl)
        sc.collection.objects.link(key_o)
        rim = bpy.data.lights.new("CutRim", "AREA")
        rim.size = 1.2
        rim.color = (0.8, 0.9, 1.0)
        rim_o = bpy.data.objects.new("CutRim", rim)
        sc.collection.objects.link(rim_o)
        for k, (f, loc, tgt, lens, push, fs) in enumerate(self.cuts):
            f_end = self.cuts[k + 1][0] - 1 if k + 1 < len(self.cuts) else self.frames
            cd = bpy.data.cameras.new(f"Cut{k:02d}")
            cd.lens = lens
            cd.clip_start = 0.02
            cam = bpy.data.objects.new(f"Cut{k:02d}", cd)
            sc.collection.objects.link(cam)
            d = tgt - loc
            rot = d.to_track_quat("-Z", "Y").to_euler()
            cam.rotation_euler = rot
            loc2 = loc + d.normalized() * min(push * d.length, 0.5)
            key(cam, "location", [(f, loc), (f_end, loc2)], "LINEAR")
            if fs:
                cd.dof.use_dof = True
                cd.dof.aperture_fstop = fs
                cd.dof.focus_distance = (tgt - (loc + loc2) / 2).length
            m = sc.timeline_markers.new(f"cut{k:02d}", frame=f)
            m.camera = cam
            if k == 0:
                sc.camera = cam
            # 컷마다 얼굴·물건을 비추는 키 조명(왼쪽 위)과 뒤쪽 윤곽 조명
            right = d.normalized().cross(V((0, 0, 1))).normalized()
            dist = max(0.6, d.length)
            kp = loc - right * 0.6 * dist + V((0, 0, 0.5 * dist)) + d * 0.15
            rp = tgt + d.normalized() * 1.2 * dist + V((0, 0, 0.6 * dist)) + right * 0.4 * dist
            en = min(1500.0, max(8.0, 22.0 * dist * dist))
            for o_, p_, e_ in ((key_o, kp, en), (rim_o, rp, en * 1.3)):
                o_.location = p_
                o_.rotation_euler = (tgt - p_).to_track_quat("-Z", "Y").to_euler()
                o_.data.energy = e_
                for ff in (f, f_end):  # 컷 시작·끝에 같은 값 → 컷 안에서는 변하지 않음
                    o_.keyframe_insert("location", frame=ff)
                    o_.keyframe_insert("rotation_euler", frame=ff)
                    o_.data.keyframe_insert("energy", frame=ff)
        for o_ in (key_o, rim_o):
            for ad in (o_.animation_data, o_.data.animation_data):
                if ad and ad.action:
                    for fc in ad.action.fcurves:
                        for kp_ in fc.keyframe_points:
                            kp_.interpolation = "CONSTANT"


def ep09_ypres(frames=1800, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep09-ypres", "script.json")
    C = Cues(cues, json.load(open(sc_path, encoding="utf-8")))
    random.seed(9)
    rnd = random.Random(9)
    sc = bpy.context.scene
    sc["own_lights"] = 1
    sc["sat"], sc["light"], sc["agx_look"], sc["exposure"] = 1.35, 0.95, "AgX - Punchy", -0.35
    sc.cycles.transparent_max_bounces = 24
    lib.world((0.4, 0.5, 0.65), 1.0)

    # ---- 재질 (배경은 차가운 회청·올리브, 사람은 따뜻한 카키, 가스만 진한 누런 초록) ----
    mud = tex_mat("Mud", (0.12, 0.1, 0.07), (0.2, 0.16, 0.1), scale=0.5, bump=0.6)
    field = tex_mat("Field", (0.12, 0.17, 0.06), (0.24, 0.3, 0.1), scale=0.35, bump=0.5)
    wall = tex_mat("Plank", (0.16, 0.09, 0.04), (0.3, 0.18, 0.08), scale=6.0, bump=0.3, axis="Z")
    duck = tex_mat("Duck", (0.28, 0.18, 0.09), (0.46, 0.32, 0.17), scale=8.0, bump=0.3, axis="X")
    bag_m = tex_mat("Sandbag", (0.36, 0.3, 0.19), (0.48, 0.4, 0.26), scale=18, bump=0.5)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1)
    bag = bpy.context.object
    bag.scale = (0.27, 0.17, 0.11)
    bpy.ops.object.transform_apply(scale=True)
    for p in bag.data.polygons:
        p.use_smooth = True
    bag.data.materials.append(bag_m)
    bag_me = bag.data
    bpy.data.objects.remove(bag)
    gas = gas_mat()
    gme = blob_mesh()
    gme.materials.append(gas)
    steel = lib.mat("CylSteel", (0.22, 0.27, 0.24), rough=0.35, metal=0.7)
    brass = lib.mat("Brass", (0.75, 0.55, 0.2), rough=0.3, metal=0.9)
    hose_m = lib.mat("Hose", (0.08, 0.08, 0.07), rough=0.6)

    ground_blocks(field)
    build_field(mud, wall, duck, bag_me, bag_m, 0.0, front=1)
    build_field(mud, wall, duck, bag_me, bag_m, GY, x0=-16, x1=16, front=-1)
    for i in range(10):  # 무인지대 포탄 구덩이 (위치 설명용 아님 — 바닥 질감 정도로 적게)
        bpy.ops.mesh.primitive_torus_add(major_radius=rnd.uniform(0.8, 1.6), minor_radius=0.25,
                                         location=(rnd.uniform(-14, 14), rnd.uniform(8, GY - 8), 0.0))
        c_ = bpy.context.object
        c_.scale.z = 0.35
        c_.data.materials.append(mud)

    # 철조망 말뚝 줄 (무인지대 거리감)
    post_m = lib.mat("Post", (0.2, 0.13, 0.07), rough=0.9)
    wire_m = lib.mat("Wire", (0.25, 0.25, 0.25), rough=0.5, metal=0.6)
    for yw in (6.0, GY - 6.0):
        for k in range(-12, 13):
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.04, depth=1.2, location=(k * 1.2, yw, 0.5))
            o = bpy.context.object
            o.rotation_euler.x = rnd.uniform(-0.12, 0.12)
            o.data.materials.append(post_m)
        for zz in (0.35, 0.75):
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.008, depth=29, location=(0, yw, zz))
            o = bpy.context.object
            o.rotation_euler.y = math.pi / 2
            o.data.materials.append(wire_m)

    # ---- 해: 늦은 오후(오후 5시) → 마지막은 노을 ----
    sun = lib.sun(rot=(math.radians(62), 0, math.radians(-120)), energy=2.2, color=(1.0, 0.93, 0.82), angle=3)
    for f, (e, col) in [(1, (2.2, (1.0, 0.93, 0.82))), (C.start(12) - 1, (2.2, (1.0, 0.93, 0.82))),
                        (C.start(12), (2.0, (1.0, 0.6, 0.32)))]:
        sun.data.energy = e
        sun.data.color = col
        sun.data.keyframe_insert("energy", frame=f)
        sun.data.keyframe_insert("color", frame=f)

    # ---- 사람: 연합군 병사 톰(주인공) · 화학을 아는 맥 · 둑 위로 올라간 병사 ----
    tom = Hm.human("Tom", "uk", loc=(0, 0.45, -D), coat=False, skin=(0.78, 0.5, 0.36), cloth=(0.3, 0.25, 0.13))
    mac = Hm.human("Mac", "uk", loc=(-1.35, 0.45, -D), coat=False, skin=(0.8, 0.6, 0.46), cloth=(0.27, 0.24, 0.14))
    top = Hm.human("Top", "uk", loc=(3.0, TW + 0.35, 0.66), rot_z=math.pi, rifle=True, coat=False)
    white = lib.mat("Cloth", (0.86, 0.83, 0.72), rough=0.9)
    flannel = tex_mat("Flannel", (0.28, 0.25, 0.17), (0.34, 0.3, 0.2), scale=60, bump=0.2)
    mica = lib.mat("Mica", (0.05, 0.07, 0.08), rough=0.08, metal=0.3)
    with at_origin(tom):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.108, depth=0.085, location=(0, 0.004, 1.615))
        mask = bpy.context.object
        mask.name = "TomMask"
        mask.scale = (1.0, 1.06, 1.0)
        mask.data.materials.append(white)
        Hm._bone_attach(mask, tom, "head")
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.145, location=(0, 0.0, 1.635))
        hood = bpy.context.object
        hood.name = "TomHood"
        hood.scale = (1.0, 1.06, 1.32)
        hood.data.materials.append(flannel)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.152, 1.685))
        win = bpy.context.object
        win.name = "TomHoodWindow"
        win.scale = (0.13, 0.02, 0.055)
        win.data.materials.append(mica)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.085, minor_radius=0.025, location=(0, 0, 1.47))
        col = bpy.context.object
        col.name = "TomHoodCollar"
        col.data.materials.append(flannel)
        for o in (hood, win, col):
            Hm._bone_attach(o, tom, "head" if o is not col else "neck")
    f_hood = C.word(11, "방독")
    f_mask = C.word(8, "코와")
    M.hide_until(mask, f_mask)
    M.hide_from(mask, f_hood)
    for o in (hood, win, col):
        M.hide_until(o, f_hood)

    # 자세
    LOOK_UP = {"head": (-14, 0, 0)}
    Hm.pose(tom, "stand", 1, LOOK_UP)
    Hm.pose(tom, "stand", C.end(0), LOOK_UP)
    Hm.pose(tom, "stand", C.start(1))
    Hm.pose(tom, "stand", C.start(6) - 2)
    Hm.pose(tom, "crouch", C.start(6), {"head": (-6, 0, 0)})
    Hm.pose(tom, "crouch", C.end(6))
    Hm.pose(tom, "stand", C.start(7))
    MASK_HAND = {"upper_arm.R": (-60, 0, 20), "forearm.R": (-95, 0, 0)}  # 천을 코에 대고 누름
    Hm.pose(tom, "stand", f_mask - 4)
    Hm.pose(tom, "stand", f_mask, MASK_HAND)
    Hm.pose(tom, "stand", C.end(9), MASK_HAND)
    Hm.pose(tom, "stand", C.start(11))
    Hm.pose(tom, "stand", C.start(12), LOOK_UP)
    Hm.pose(mac, "stand", 1)
    f_how = C.word(7, "방법")
    Hm.pose(mac, "stand", f_how - 4)
    Hm.pose(mac, "hand_out", f_how)
    Hm.pose(mac, "hand_out", C.end(7) + 6)
    Hm.pose(mac, "stand", C.end(7) + 14)
    Hm.pose(top, "aim", 1)
    f_up = C.word(6, "올라가면")
    M.hide_until(top, f_up - 1)
    M.hide_from(top, C.start(7))

    # ==== 가스 구름 (덩어리 60개를 한 묶음으로 이동) ====
    cloud = empty("CloudRoot", (0, 6.0, -0.3))
    for i in range(22):
        for r in range(3):
            x = -24 + i * 2.3 + rnd.uniform(-0.6, 0.6)
            rr = rnd.uniform(1.5, 2.4)
            blob(gme, gas, f"Gas{i}_{r}", (x, r * 2.2 + rnd.uniform(0, 0.8), rr * 0.55 + r * 0.25),
                 (rr * 1.15, rr, rr * 0.75), cloud)
    f1 = C.start(1)
    f_all = C.word(2, "한꺼번에")
    f_l3e = C.end(3)
    key(cloud, "location", [(1, V((0, 2.9, 0.9))), (C.end(0), V((0, 1.5, 0.3))), (f1 - 1, V((0, 1.4, 0.3))),
                            (f1, V((0, GY - 9, -3))), (f_all - 1, V((0, GY - 9, -3))), (f_all, V((0, GY - 9, 0))),
                            (f_l3e, V((0, 1.0, 0))), (C.start(6) - 4, V((0, -9.0, 0))), (frames, V((0, -20.0, 0)))])
    key(cloud, "scale", [(f1 - 1, V((1, 1, 1))), (f1, V((1, 0.02, 0.05))), (f_all, V((1, 0.02, 0.05))),
                         (f_all + 40, V((1, 1, 1)))])
    # 노즐마다 뿜어져 나오는 가스 줄기 (넓은 컷) + 주인공 가스통 클로즈업 밸브
    jets = []
    hero_wheel = None
    for k in range(-8, 9):
        x = k * 1.8
        wheel, nz = cylinder_set(x, steel, brass, hose_m, hero=(k == 0))
        if k == 0:
            hero_wheel = wheel
        j = blob(gme, gas, f"GasJet{k}", nz, (0.01, 0.01, 0.01))
        f0 = f_all + abs(k) % 3
        key(j, "scale", [(f0, V((0.01, 0.01, 0.01))), (f0 + 18, V((0.45, 2.4, 0.5))), (f_l3e, V((0.6, 3.0, 0.7)))])
        key(j, "location", [(f0, nz), (f0 + 18, nz + V((0, -2.4, 0.15))), (f_l3e, nz + V((0, -3.0, 0.2)))])
        M.hide_from(j, C.start(4))
        jets.append(j)
    f_valve = C.word(2, "밸브")
    key(hero_wheel, "rotation_euler", [(f_valve - 2, V((0, 0, 0))), (f_valve + 22, V((0, 0, math.radians(540))))])
    hero_puffs = []
    for k in range(5):  # 손잡이가 돌면 밸브 이음매에서 새어 나오는 첫 가스
        p = blob(gme, gas, f"GasPuff{k}", V((0.0, GY - 0.72, -D + 1.62)), (0.01, 0.01, 0.01))
        f0 = f_valve + 10 + k * 5
        key(p, "scale", [(f0, V((0.01,) * 3)), (f0 + 20, V((0.16 + 0.04 * k,) * 3))])
        key(p, "location", [(f0, V((0.0, GY - 0.72, -D + 1.6))),
                            (f0 + 20, V((0.08 * (k - 2), GY - 0.9, -D + 1.75 + 0.06 * k)))])
        M.hide_from(p, C.start(3))
        hero_puffs.append(p)

    # ==== 참호 바닥에 고이는 가스 (본 참호) ====
    tg = empty("TrenchGasRoot", (0, 0, -D))
    for i in range(30):
        x = -14 + i * 0.95 + rnd.uniform(-0.2, 0.2)
        blob(gme, gas, f"GasT{i}", (x, rnd.uniform(-0.15, 0.15), 0.55), (1.05, 0.82, 0.8), tg)
    f_flow, f_pool = C.word(5, "흘러"), C.word(5, "고이죠")
    key(tg, "scale", [(1, V((1, 1, 0.01))), (f_flow, V((1, 1, 0.01))), (f_pool + 12, V((1, 1, 1.0))),
                      (C.start(6), V((1, 1, 0.75))), (C.start(7) - 1, V((1, 1, 0.75))), (C.start(7), V((1, 1, 0.42)))])

    # ==== 단면 모형 (공기보다 무거운 가스가 땅을 타고 와서 참호로 흘러내림) ====
    earth = tex_mat("EarthCut", (0.18, 0.11, 0.06), (0.3, 0.19, 0.1), scale=1.2, bump=0.4)
    grass = lib.mat("DioGrass", (0.25, 0.36, 0.14), rough=0.9)
    for nm, (ya, yb) in {"DioL": (-9, -TW), "DioR": (TW, 12)}.items():
        box(nm, (XS, (ya + yb) / 2, -2.0), (6, yb - ya, 4.0), earth)
        box(nm + "Grass", (XS, (ya + yb) / 2, 0.03), (6, yb - ya, 0.06), grass)
    box("DioFloor", (XS, 0, -D - 1.0), (6, 2 * TW, 2.0), earth)
    dg = empty("DioGas", (XS, 9.0, 0.0))
    for i in range(12):
        blob(gme, gas, f"GasD{i}", (rnd.uniform(-2.4, 2.4), i * 0.75, 0.35), (0.9, 1.0, 0.45), dg)
    key(dg, "location", [(C.start(4), V((XS, 9.0, 0.0))), (C.end(4), V((XS, 0.9, 0.0))), (C.end(5), V((XS, 0.4, 0.0)))])
    df = empty("DioFill", (XS, 0, -D))
    for i in range(6):
        blob(gme, gas, f"GasF{i}", (-2.5 + i * 1.0, 0, 0.6), (0.85, 0.9, 0.75), df)
    key(df, "scale", [(1, V((1, 1, 0.01))), (f_flow, V((1, 1, 0.01))), (f_pool + 10, V((1, 1, 1.0)))])
    glow_m = M.emit_mat("ArrowGlow", (1.0, 0.85, 0.2), 6.0)
    arr = arrow_down("FlowArrow", (XS - 3.15, 0, -0.35), glow_m, size=0.7)
    M.hide_until(arr, f_flow)
    M.hide_from(arr, C.start(6))
    mini = Hm.human("Mini", "uk", loc=(XS - 2.3, 0.0, -D), rot_z=-math.pi / 2, coat=False, lod=1)
    Hm.pose(mini, "stand", 1)
    Hm.pose(mini, "stand", f_pool - 4)
    Hm.pose(mini, "crouch", f_pool + 4)

    # ==== 총알 (둑 위로 올라가면) ====
    tracer = M.emit_mat("Tracer", (1.0, 0.45, 0.12), 25.0)
    f_shot = C.word(6, "총알")
    for i in range(12):
        side_ = 1 if i % 2 else -1
        a = V((3.0 + side_ * rnd.uniform(0.4, 1.4), GY - 4, rnd.uniform(1.0, 2.2)))
        b = V((3.0 + side_ * rnd.uniform(0.3, 1.0), -8.0, rnd.uniform(0.9, 2.0)))
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.02, depth=1.4, location=a)
        t = bpy.context.object
        t.name = f"Tracer{i}"
        t.data.materials.append(tracer)
        t.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
        f0 = f_shot - 6 + i * 3
        M.hide_until(t, f0)
        key(t, "location", [(f0, a), (f0 + 10, b)])
        M.hide_from(t, f0 + 11)

    # ==== 수통과 천 (확대) ====
    board = tex_mat("Board", (0.3, 0.19, 0.1), (0.5, 0.34, 0.18), scale=7.0, bump=0.3, axis="X")
    box("MacroBoard", (XM, 0, -0.03), (1.4, 1.4, 0.06), board)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=40, y_subdivisions=40, size=0.42, location=(XM, 0, 0.012))
    cloth = bpy.context.object
    cloth.name = "WetCloth"
    for v in cloth.data.vertices:
        v.co.z += 0.008 * math.sin(v.co.x * 40) + 0.006 * noise.noise(v.co * 25)
    for p in cloth.data.polygons:
        p.use_smooth = True
    cm = lib.mat("ClothWet", (0.86, 0.83, 0.72), rough=0.9)
    cloth.data.materials.append(cm)
    cbc = cm.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    f_wet = C.word(8, "적셔")
    for f, c in [(f_wet, (0.86, 0.83, 0.72, 1)), (f_wet + 24, (0.55, 0.52, 0.42, 1))]:
        cbc.default_value = c
        cbc.keyframe_insert("default_value", frame=f)
    felt = tex_mat("Felt", (0.36, 0.33, 0.24), (0.46, 0.42, 0.3), scale=80, bump=0.2)
    metal = lib.mat("CanteenNeck", (0.6, 0.6, 0.58), rough=0.3, metal=0.9)
    ct = canteen("Canteen", (XM + 0.12, 0.05, 0.34), felt, metal)
    key(ct, "rotation_euler", [(1, V((0, math.radians(-118), 0)))])
    water = lib.mat("Water", (0.55, 0.75, 0.95), rough=0.05)
    wp = water.node_tree.nodes["Principled BSDF"]
    wp.inputs["Transmission Weight"].default_value = 0.6
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.009, depth=0.26, location=(XM - 0.05, 0.05, 0.15))
    stream = bpy.context.object
    stream.name = "WaterStream"
    stream.rotation_euler.y = math.radians(-14)
    stream.data.materials.append(water)
    M.hide_until(stream, f_wet - 2)
    M.hide_from(stream, f_wet + 34)
    # 9문장: 물이 없다 — 수통을 거꾸로 흔들어도 한 방울
    f9 = C.start(9)
    shake = [(f9 - 1, V((0, math.radians(-118), 0))), (f9 + 4, V((0, math.radians(-175), 0)))]
    for k in range(6):
        shake.append((f9 + 8 + k * 4, V((math.radians(8 * (1 if k % 2 else -1)), math.radians(-175), 0))))
    key(ct, "rotation_euler", shake)
    key(ct, "location", [(f9 - 1, V((XM + 0.12, 0.05, 0.34))), (f9 + 4, V((XM + 0.02, 0.05, 0.4)))])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=(XM + 0.02, 0.05, 0.22))
    drop = bpy.context.object
    drop.name = "LastDrop"
    drop.scale.z = 1.4
    drop.data.materials.append(water)
    M.hide_until(drop, f9 + 20)
    key(drop, "location", [(f9 + 20, V((XM + 0.02, 0.05, 0.22))), (f9 + 30, V((XM + 0.02, 0.05, 0.02)))])
    M.hide_from(drop, f9 + 31)

    # ==== 천의 올 (더 확대): 가스 알갱이가 젖은 천에 붙잡히고 몇 개만 폐로 ====
    th_me = None
    thread_m = lib.mat("Thread", (0.5, 0.45, 0.33), rough=0.9)
    for axis in ("X", "Z"):
        for k in range(15):
            u = -0.49 + k * 0.07
            if axis == "X":
                bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.017, depth=1.05, location=(XW, 0.012 * (k % 2), u))
                o = bpy.context.object
                o.rotation_euler.y = math.pi / 2
            else:
                bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.017, depth=1.05, location=(XW + u, -0.012 * (k % 2), 0))
                o = bpy.context.object
            o.name = f"Thread{axis}{k}"
            o.data.materials.append(thread_m)
    pink = lib.mat("LungPink", (0.85, 0.45, 0.45), rough=0.6)
    lg = lungs(V((XW, -1.35, -0.05)), pink)
    pm = M.emit_mat("Chlorine", (0.6, 0.95, 0.05), 8.0)
    f10, f_catch = C.start(10), C.word(10, "붙잡혀")
    for i in range(40):
        a = V((XW + rnd.uniform(-0.45, 0.45), rnd.uniform(1.4, 2.2), rnd.uniform(-0.42, 0.42)))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.03, location=a)
        g = bpy.context.object
        g.name = f"ClGrain{i}"
        g.data.materials.append(pm)
        stop = V((a.x, 0.035, a.z))
        through = i % 8 == 0  # 몇 개만 빠져나감
        kv = [(f10 - 4, a), (f_catch + rnd.randint(-4, 4), stop)]
        if through:
            kv.append((C.end(10) + 6, V((XW + (a.x - XW) * 0.4, -1.2, a.z * 0.4))))
        key(g, "location", kv)

    # ==== 컷 ====
    T = Cutter(frames)
    th = V((0, 0.45, -D + 1.66))          # 톰 머리
    T.add(1, (0.1, -0.5, -0.92), (0.0, 0.9, -0.15), lens=24, push=0.06)                    # 훅: 톰 얼굴 + 둑 너머 차오르는 구름
    T.add(C.word(0, "구름"), (0.9, -3.4, 1.0), (0.0, 0.8, -0.1), lens=28, push=0.12)           # 뒤 높은 곳: 참호의 톰 + 둑을 넘는 구름 벽
    T.add(f1, (5, -11, 9), (0, 15, -0.5), lens=26, push=0.05)                          # 규모: 두 참호와 무인지대
    T.add(C.start(2), (0.22, GY + 0.55, -D + 1.5), (0.0, GY - 0.72, -D + 1.52), lens=40, push=0.1, fstop=2.8)  # 밸브 클로즈업
    T.add(f_all, (-11, GY - 13, 2.6), (1.5, GY - 1.5, 0.2), lens=28, push=0.06)              # 노즐 17개가 한꺼번에
    T.add(C.start(3), (2.2, 5.5, 0.35), (0.0, 26.0, 2.4), lens=24, push=0.15)                 # 땅바닥에서 본 다가오는 구름
    T.add(C.word(3, "바람"), (-34, 15, 13), (0, 17, 0), lens=30, push=0.04)                    # 옆에서 본 바람길
    T.add(C.start(4), (XS - 9, 3.2, 0.4), (XS - 3, 2.6, -0.7), lens=30, push=0.06)          # 단면: 땅을 타고 오는 가스
    T.add(C.start(5), (XS - 6.0, 0.4, -0.4), (XS - 3, 0.05, -0.55), lens=32, push=0.08)       # 단면: 참호로 흘러내림
    T.add(f_pool, (0.38, -0.62, -1.62), (0.0, 0.45, -1.88), lens=35, push=0.1, fstop=4)       # 장화가 잠기는 바닥
    T.add(C.start(6), (0.2, -0.85, -1.0), (0.0, 0.45, -0.98), lens=28, push=0.08)             # 웅크린 톰
    T.add(f_up, (3.7, 7.0, 1.45), (3.0, TW + 0.35, 1.5), lens=35, push=0.08)                  # 둑 위 병사 + 총알
    T.add(C.start(7), (-1.05, -0.85, -0.5), (-1.35, 0.45, -0.48), lens=30, push=0.08)        # 맥이 방법을 알려 줌
    T.add(f_how, (0.14, -0.5, -0.38), th + V((0, 0, -0.06)), lens=35, push=0.06, fstop=4)     # 톰 반응
    T.add(C.start(8), (XM + 0.35, -0.55, 0.78), (XM + 0.05, 0.05, -0.04), lens=35, push=0.1, fstop=3.2)  # 수통 물을 천에
    T.add(f_mask, (0.06, -0.42, -0.36), th + V((0, 0, -0.07)), lens=40, push=0.05, fstop=4)   # 천으로 코·입
    T.add(C.start(9), (XM + 0.4, -0.7, 0.42), (XM + 0.02, 0.05, 0.28), lens=35, push=0.08, fstop=3.2)  # 빈 수통
    T.add(C.word(9, "오줌"), (-0.16, -0.46, -0.42), th + V((0, 0, -0.06)), lens=40, push=0.05, fstop=4)
    T.add(f10, (XW + 0.85, 1.55, 0.35), (XW, 0.0, 0.0), lens=35, push=0.08)                  # 천 올에 붙잡히는 알갱이
    T.add(C.word(10, "폐로"), (XW - 0.45, -2.6, 0.25), (XW + 0.05, -0.9, -0.03), lens=35, push=0.06)  # 몇 개만 폐로
    T.add(C.start(11), (0.42, -0.82, -0.62), th + V((0, 0, -0.12)), lens=30, push=0.06)
    T.add(f_hood, (0.05, -0.4, -0.33), th + V((0, 0, -0.05)), lens=40, push=0.06, fstop=4)    # 방독 두건
    T.add(C.start(12), (6, -7.5, 5), (0, 5, -1.0), lens=26, push=0.04)                     # 노을 속 참호
    T.add(C.word(12, "공기는"), (0.25, -0.75, -1.25), th + V((0, 0, -0.08)), lens=28, push=0.06)
    T.add(C.start(13), (0.0, -0.95, -0.42), th + V((0, 0, -0.1)), lens=30, push=0.1)
    T.build()

    sc["checks"] = json.dumps([
        [12, ["TomHead"]], [C.word(0, "구름") + 8, ["TomHead", "Gas11_0"]], [f_valve + 6, ["WheelRim0.0"]],
        [f_all + 20, ["GasJet0"]], [C.end(4) - 6, ["GasD3"]], [f_flow + 8, ["FlowArrowShaft"]],
        [C.start(6) + 6, ["TomHead"]], [f_up + 6, ["TopHead"]], [C.start(7) + 6, ["MacHead"]],
        [C.start(8) + 6, ["CanteenBody", "WetCloth"]], [f_mask + 4, ["TomMask"]], [C.word(10, "폐로") + 6, ["Lung1"]],
        [f_hood + 4, ["TomHoodWindow"]], [C.start(13) + 8, ["TomHood"]]])
    return 1, frames


SHOTS9 = {"ep09_ypres": ep09_ypres}
