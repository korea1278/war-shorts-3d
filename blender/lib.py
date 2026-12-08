"""war-shorts-3d 공용 블렌더 도구 — 장면(안개·땅·빛·카메라)과 모델 불러오기.

모든 장면 스크립트는 `blender -b -P blender/render_shot.py -- <shot.json> <출력폴더>` 로 실행된다.
세로 쇼츠 1080×1920, Cycles(CPU) + OpenImageDenoise.
"""
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")


# ---------- 기본 ----------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(res_pct=100, samples=48, fps=30, w=1080, h=1920):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.max_bounces = 4
    sc.cycles.volume_bounces = 0
    sc.cycles.volume_step_rate = 4.0
    sc.cycles.volume_max_steps = 256
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = res_pct
    sc.render.fps = fps
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.film_transparent = False
    return sc


def mat(name, color, rough=0.6, metal=0.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = emit_strength
    return m


# ---------- 환경 ----------
def world(color=(0.05, 0.06, 0.07), strength=1.0):
    w = bpy.data.worlds.new("W")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength
    return w


def fog_box(size=(80, 80, 30), center=(0, 10, 10), density=0.035, color=(0.8, 0.82, 0.85), anisotropy=0.35):
    """안개 = 장면을 감싸는 볼륨 상자 (월드 볼륨보다 빠름)"""
    bpy.ops.mesh.primitive_cube_add(location=center)
    c = bpy.context.object
    c.name = "Fog"
    c.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    m = bpy.data.materials.new("FogMat")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*color, 1)
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    c.data.materials.append(m)
    c.visible_shadow = False
    return c


def ground(size=120, slope=0.0, noise=1.2, color=(0.16, 0.13, 0.10), detail=200, seed=3):
    """흙바닥 — 경사(slope: y 1m당 높이)와 울퉁불퉁한 언덕"""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=detail, y_subdivisions=detail, size=size, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "Ground"
    tex = bpy.data.textures.new("gnoise", "CLOUDS")
    tex.noise_scale = 6.0
    tex.noise_depth = 3
    d = g.modifiers.new("disp", "DISPLACE")
    d.texture = tex
    d.strength = noise
    d.mid_level = 0.5
    if slope:
        for v in g.data.vertices:
            v.co.z += max(0.0, v.co.y) * slope
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("Dirt")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.95
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 14.0
    n.inputs["Detail"].default_value = 10.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (color[0] * 0.55, color[1] * 0.55, color[2] * 0.55, 1)
    ramp.color_ramp.elements[1].color = (*color, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    g.data.materials.append(m)
    return g


def ground_height(g, x, y):
    """지면 높이를 레이캐스트로 구한다 (모디파이어 반영)"""
    dg = bpy.context.evaluated_depsgraph_get()
    ge = g.evaluated_get(dg)
    inv = ge.matrix_world.inverted()
    o = inv @ Vector((x, y, 500))
    ok, loc, _n, _i = ge.ray_cast(o, Vector((0, 0, -1)))
    return (ge.matrix_world @ loc).z if ok else 0.0


def sun(rot=(math.radians(70), 0, math.radians(160)), energy=3.0, color=(1.0, 0.86, 0.7), angle=2.0):
    bpy.ops.object.light_add(type="SUN", rotation=rot)
    s = bpy.context.object
    s.data.energy = energy
    s.data.color = color
    s.data.angle = math.radians(angle)
    return s


def area(loc, rot, energy=800, size=8, color=(0.7, 0.8, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
    a = bpy.context.object
    a.data.energy = energy
    a.data.size = size
    a.data.color = color
    return a


def flashes(points, frames, energy=40000, color=(1.0, 0.55, 0.25), dur=4):
    """멀리 안개 속 포탄 섬광 — 점광원을 프레임마다 켰다 끔"""
    out = []
    for (p, f0) in zip(points, frames):
        bpy.ops.object.light_add(type="POINT", location=p)
        l = bpy.context.object
        l.data.color = color
        l.data.shadow_soft_size = 3
        for f, e in [(f0 - 1, 0), (f0, energy), (f0 + 1, energy * 0.6), (f0 + dur, 0)]:
            l.data.energy = e
            l.data.keyframe_insert("energy", frame=f)
        out.append(l)
    return out


def camera(loc, look_at, lens=35, shake=0.0, frame_end=120, dolly=None):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36
    bpy.context.scene.camera = cam
    tgt = bpy.data.objects.new("CamTarget", None)
    bpy.context.collection.objects.link(tgt)
    tgt.location = look_at
    tc = cam.constraints.new("TRACK_TO")
    tc.target = tgt
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"
    if dolly:  # [(frame, (x,y,z)), ...]
        for f, p in dolly:
            cam.location = p
            cam.keyframe_insert("location", frame=f)
    if shake:
        cam.keyframe_insert("location", frame=1)
        act = cam.animation_data.action
        for fc in act.fcurves:
            m = fc.modifiers.new("NOISE")
            m.scale = 30
            m.strength = shake
    return cam, tgt


# ---------- 모델 ----------
def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def horse(loc=(0, 0, 0), heading_deg=0, length=2.3, coat=(0.16, 0.07, 0.03), gallop=True, speed=1.0):
    """말 (three.js 예제 Horse.glb, MIT) — 원본 머리는 -Y 방향. heading_deg 0 = +Y(앞쪽)로 달림"""
    objs = import_glb(os.path.join(ASSETS, "models", "Horse.glb"))
    m = [o for o in objs if o.type == "MESH"][0]
    s = length / 323.0
    root = bpy.data.objects.new("HorseRoot", None)
    bpy.context.collection.objects.link(root)
    for o in objs:
        if o.parent is None:
            o.parent = root
    m.scale = (s, s, s)
    m.rotation_mode = "XYZ"
    m.rotation_euler = (0, 0, math.pi)  # 원본 머리는 -Y → +Y로 돌림
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(heading_deg))
    # 매끈하게 + 밤색 털
    sub = m.modifiers.new("sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    for p in m.data.polygons:
        p.use_smooth = True
    coat_m = bpy.data.materials.new("Coat")
    coat_m.use_nodes = True
    pb = coat_m.node_tree.nodes["Principled BSDF"]
    pb.inputs["Base Color"].default_value = (*coat, 1)
    pb.inputs["Roughness"].default_value = 0.45
    pb.inputs["Sheen Weight"].default_value = 0.6
    pb.inputs["Coat Weight"].default_value = 0.15
    m.data.materials.clear()
    m.data.materials.append(coat_m)
    if m.animation_data and m.animation_data.action and not gallop:
        m.animation_data.action = None
    if m.data.shape_keys and m.data.shape_keys.animation_data and m.data.shape_keys.animation_data.action:
        act = m.data.shape_keys.animation_data.action
        if gallop:
            for fc in act.fcurves:
                fc.modifiers.new("CYCLES")
            # 36프레임(원본 24fps 기준 1.5초) 달리기 한 주기 → speed로 속도 조절
            sk = m.data.shape_keys
            strip_scale = 1.0 / max(0.2, speed)
            sk.animation_data.action = None
            tr = sk.animation_data.nla_tracks.new()
            st = tr.strips.new("gallop", 1, act)
            st.scale = strip_scale * 0.8
            st.repeat = 40
        else:
            sk.animation_data.action = None
    return root, m


def ammo_packs(parent_root, horse_mesh=None, length=2.3):
    """말 등 양옆에 매단 탄약 상자 두 개 + 안장 천 — 말 등 꼭짓점에 붙여서 달릴 때 같이 들썩이게"""
    wood = mat("AmmoWood", (0.13, 0.11, 0.06), rough=0.8)
    cloth = mat("Saddle", (0.09, 0.1, 0.07), rough=0.9)
    k = length / 2.3
    anchor = None
    if horse_mesh is not None:
        # 원본 메시 좌표(머리 -Y)에서 몸통 가운데 윗부분 꼭짓점 하나를 고름
        vs = horse_mesh.data.vertices
        ys = [v.co.y for v in vs]
        ymid = (min(ys) + max(ys)) / 2 + (max(ys) - min(ys)) * 0.06
        top = max(v.co.z for v in vs if abs(v.co.y - ymid) < 25)
        anchor = min(vs, key=lambda v: (v.co.y - ymid) ** 2 + (v.co.x) ** 2 * 4 + (v.co.z - top) ** 2).index
    out = []
    parts = [((-0.25, 0.0, -0.16), (0.11, 0.34, 0.22), wood), ((0.25, 0.0, -0.16), (0.11, 0.34, 0.22), wood), ((0, 0, 0.02), (0.3, 0.42, 0.05), cloth)]
    for (off, sc_, mt) in parts:
        bpy.ops.mesh.primitive_cube_add(size=1)
        b = bpy.context.object
        b.scale = tuple(x * k for x in sc_)
        b.data.materials.append(mt)
        bev = b.modifiers.new("bev", "BEVEL"); bev.width = 0.012
        if anchor is not None:
            b.parent = horse_mesh
            b.parent_type = "VERTEX"
            b.parent_vertices = (anchor, 0, 0)
            # 꼭짓점 부모는 부모 크기를 물려받지 않음 → 월드 크기 그대로
            b.scale = tuple(x * k for x in sc_)
            b.location = tuple(o * k for o in off)
        else:
            b.parent = parent_root
            b.location = (off[0] * k, 0.05 * k, 1.1 * k + off[2])
        out.append(b)
    return out


def move_along(obj, pts, f0, f1, g=None, lift=0.0):
    """obj를 점들을 따라 f0→f1 사이에 이동(지면 높이 맞춤), 진행 방향으로 회전"""
    n = len(pts) - 1
    for i, p in enumerate(pts):
        f = f0 + (f1 - f0) * i / max(1, n)
        z = (ground_height(g, p[0], p[1]) if g else 0) + lift
        obj.location = (p[0], p[1], z)
        obj.keyframe_insert("location", frame=f)
        if i < n:
            q = pts[i + 1]
            yaw = math.atan2(q[1] - p[1], q[0] - p[0]) - math.pi / 2
            obj.rotation_euler = (0, 0, yaw)
            obj.keyframe_insert("rotation_euler", frame=f)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


# ---------- 소품 ----------
def rocks(g, n=40, area=(-12, 12, -6, 40), seed=1, avoid=None):
    import random
    rnd = random.Random(seed)
    rm = mat("Rock", (0.2, 0.19, 0.17), rough=0.9)
    for i in range(n):
        x = rnd.uniform(area[0], area[1]); y = rnd.uniform(area[2], area[3])
        if avoid and abs(x - avoid(y)) < 1.6:
            continue
        r = rnd.uniform(0.15, 0.7)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(x, y, ground_height(g, x, y) + r * 0.3))
        o = bpy.context.object
        o.scale = (rnd.uniform(0.8, 1.6), rnd.uniform(0.8, 1.4), rnd.uniform(0.4, 0.8))
        o.rotation_euler = (rnd.random(), rnd.random(), rnd.random() * 6)
        o.data.materials.append(rm)


def stakes(g, pts, wire=True):
    """나무 말뚝 + 철조망 줄"""
    wood = mat("Stake", (0.09, 0.07, 0.05), rough=0.9)
    wm = mat("Wire", (0.08, 0.08, 0.08), rough=0.5, metal=0.8)
    tops = []
    for (x, y) in pts:
        z = ground_height(g, x, y)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.05, depth=1.3, location=(x, y, z + 0.6))
        o = bpy.context.object
        o.rotation_euler = (0.08, -0.06, 0)
        o.data.materials.append(wood)
        tops.append((x, y, z + 1.05))
        tops.append((x, y, z + 0.55))
    if wire and len(pts) > 1:
        for k in (0, 1):
            cu = bpy.data.curves.new("wire", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.008
            sp = cu.splines.new("POLY"); seq = tops[k::2]
            sp.points.add(len(seq) - 1)
            for i, (x, y, z) in enumerate(seq):
                sp.points[i].co = (x, y, z - 0.08 * (i % 2), 1)
            ob = bpy.data.objects.new("wire", cu); bpy.context.collection.objects.link(ob)
            cu.materials.append(wm)


def smoke(center, radius=6, density=0.25, color=(0.12, 0.12, 0.12), seed=0):
    """포연 기둥 — 잡음 섞인 볼륨 구"""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=center)
    o = bpy.context.object
    o.scale = (1, 1, 1.6)
    m = bpy.data.materials.new("Smoke")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*color, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.2
    noise.inputs["Detail"].default_value = 6
    try:
        noise.noise_dimensions = "4D"
        noise.inputs["W"].default_value = seed
    except Exception:
        pass
    grad = nt.nodes.new("ShaderNodeTexGradient"); grad.gradient_type = "SPHERICAL"
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    mul2 = nt.nodes.new("ShaderNodeMath"); mul2.operation = "MULTIPLY"; mul2.inputs[1].default_value = density * 4
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], grad.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mul.inputs[0])
    nt.links.new(grad.outputs["Fac"], mul.inputs[1])
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    nt.links.new(mul2.outputs[0], vol.inputs["Density"])
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    o.data.materials.append(m)
    o.visible_shadow = False
    return o
