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
    grass = ramp.color_ramp.elements.new(0.62)
    grass.color = (color[0] * 0.9, color[1] * 1.15, color[2] * 0.55, 1)  # 마른 풀빛
    ramp.color_ramp.elements[1].position = 0.45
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


def horse(loc=(0, 0, 0), heading_deg=0, length=2.3, coat=(0.16, 0.07, 0.03), gallop=True, speed=1.0, pose_frame=None):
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
    nt = coat_m.node_tree
    pb = nt.nodes["Principled BSDF"]
    # 레클리스는 밤색 털에 흰 다리 — 메시 로컬 높이(-1~1) 기준 아래쪽 약 20%를 흰색
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.66
    mr.inputs["From Max"].default_value = -0.56
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*coat, 1)
    mix.inputs[7].default_value = (0.75, 0.72, 0.68, 1)
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 6.0
    mix2 = nt.nodes.new("ShaderNodeMix"); mix2.data_type = "RGBA"; mix2.inputs[0].default_value = 0.12
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs[0])
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(mix.outputs[2], mix2.inputs[6])
    nt.links.new(nz.outputs["Color"], mix2.inputs[7])
    nt.links.new(mix2.outputs[2], pb.inputs["Base Color"])
    pb.inputs["Roughness"].default_value = 0.45
    pb.inputs["Sheen Weight"].default_value = 0.25
    pb.inputs["Coat Weight"].default_value = 0.15
    m.data.materials.clear()
    m.data.materials.append(coat_m)
    sk = m.data.shape_keys
    act = sk.animation_data.action if (sk and sk.animation_data) else None
    if act is not None:
        if gallop:
            for fc in act.fcurves:
                fc.modifiers.new("CYCLES")
            sk.animation_data.action = None
            tr = sk.animation_data.nla_tracks.new()
            st = tr.strips.new("gallop", 1, act)
            st.scale = 0.8 / max(0.2, speed)   # speed 1.0 ≈ 28프레임에 한 걸음
            st.repeat = 60
        else:
            # 서 있는 자세: 달리기 동작의 한 프레임(pose_frame)을 굳혀 쓰거나, None이면 기본 자세(모든 키 0)
            vals = {}
            if pose_frame is not None:
                for fc in act.fcurves:
                    vals[fc.data_path] = fc.evaluate(pose_frame)
            sk.animation_data.action = None
            for kb in sk.key_blocks[1:]:
                kb.value = vals.get(f'key_blocks["{kb.name}"].value', 0.0)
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
        top = max(v.co.z for v in vs if abs(v.co.y - ymid) < 0.15)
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


# ---------- 장면 소품 (1편) ----------
def shell(loc, rot=(0, 0, 0), scale=1.0, parent=None):
    """포탄 한 발 — 황동 몸통 + 뾰족한 머리"""
    brass = bpy.data.materials.get("Brass") or mat("Brass", (0.75, 0.55, 0.22), rough=0.3, metal=1.0)
    steel = bpy.data.materials.get("ShellHead") or mat("ShellHead", (0.22, 0.24, 0.2), rough=0.5, metal=0.6)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.053 * scale, depth=0.32 * scale, location=loc, rotation=rot)
    b = bpy.context.object; b.data.materials.append(brass); bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.053 * scale, depth=0.2 * scale, location=(0, 0, 0.26 * scale))
    h = bpy.context.object; h.data.materials.append(steel); bpy.ops.object.shade_smooth()
    h.parent = b
    if parent:
        b.parent = parent
    return b


def crate_with_shells(loc, rot_z=0.0, n=6, parent=None, pop_frame=None):
    """뚜껑 열린 탄약 상자 + 위로 머리를 내민 포탄들"""
    wood = bpy.data.materials.get("AmmoWood") or mat("AmmoWood", (0.13, 0.11, 0.06), rough=0.8)
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=(0, 0, rot_z))
    c = bpy.context.object
    c.scale = (0.62, 0.34, 0.26)
    c.data.materials.append(wood)
    c.modifiers.new("bev", "BEVEL").width = 0.015
    for i in range(n):
        x = -0.24 + 0.48 * (i % 3) / 2
        y = -0.08 + 0.16 * (i // 3)
        sh = shell((0, 0, 0))
        sh.parent = c
        sh.location = (x / 0.62, y / 0.34, 0.55)
        sh.scale = (1 / 0.62, 1 / 0.34, 1 / 0.26)
    if parent:
        c.parent = parent
    if pop_frame is not None:
        c.scale = (0.001, 0.001, 0.001); c.keyframe_insert("scale", frame=pop_frame)
        c.scale = (0.68, 0.37, 0.29); c.keyframe_insert("scale", frame=pop_frame + 4)
        c.scale = (0.62, 0.34, 0.26); c.keyframe_insert("scale", frame=pop_frame + 7)
    return c


def flare(start, end, f0, f1, energy=3000):
    """조명탄 — 천천히 내려오며 주변을 하얗게 비춤"""
    bpy.ops.object.light_add(type="POINT", location=start)
    l = bpy.context.object
    l.data.energy = energy; l.data.color = (1.0, 0.95, 0.85); l.data.shadow_soft_size = 0.3
    l.keyframe_insert("location", frame=f0)
    l.location = end; l.keyframe_insert("location", frame=f1)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(0, 0, 0))
    b = bpy.context.object
    b.data.materials.append(mat("FlareGlow", (1, 1, 1), emit=(1.0, 0.95, 0.85), emit_strength=60))
    b.parent = l
    b.visible_shadow = False
    return l


def explosion(loc, f0, size=3.0, energy=250000):
    """포탄 폭발 — 번쩍이는 불덩이 + 섬광 + 흙 파편 + 연기"""
    fire = mat("Fire", (1, 0.4, 0.1), emit=(1.0, 0.45, 0.12), emit_strength=40)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=loc)
    b = bpy.context.object; b.data.materials.append(fire); b.visible_shadow = False
    for f, sc_ in [(f0 - 1, 0.01), (f0, size * 0.4), (f0 + 3, size), (f0 + 8, size * 0.6), (f0 + 12, 0.01)]:
        b.scale = (sc_, sc_, sc_ * 0.8); b.keyframe_insert("scale", frame=f)
    bpy.ops.object.light_add(type="POINT", location=(loc[0], loc[1], loc[2] + 1))
    l = bpy.context.object; l.data.color = (1.0, 0.55, 0.25); l.data.shadow_soft_size = 2
    for f, e in [(f0 - 1, 0), (f0, energy), (f0 + 4, energy * 0.5), (f0 + 14, 0)]:
        l.data.energy = e; l.data.keyframe_insert("energy", frame=f)
    import random
    rnd = random.Random(int(loc[0] * 13 + loc[1] * 7))
    dirt = bpy.data.materials.get("Rock") or mat("Rock", (0.2, 0.19, 0.17), rough=0.9)
    for i in range(18):
        bpy.ops.mesh.primitive_cube_add(size=rnd.uniform(0.08, 0.25), location=loc)
        d = bpy.context.object; d.data.materials.append(dirt)
        d.scale = (0.001, 0.001, 0.001); d.keyframe_insert("scale", frame=f0 - 1)
        d.scale = (1, 1, 1); d.keyframe_insert("scale", frame=f0)
        vx, vy, vz = rnd.uniform(-6, 6), rnd.uniform(-6, 6), rnd.uniform(6, 12)
        for k in range(0, 22, 3):
            t = k / 30
            d.location = (loc[0] + vx * t, loc[1] + vy * t, max(0, loc[2] + vz * t - 4.9 * t * t))
            d.rotation_euler = (k * 0.4, k * 0.3, 0)
            d.keyframe_insert("location", frame=f0 + k); d.keyframe_insert("rotation_euler", frame=f0 + k)
    sm = smoke((loc[0], loc[1], loc[2] + size), radius=size * 1.3, density=0.3, color=(0.1, 0.09, 0.08), seed=int(f0))
    for f, sc_ in [(f0 - 1, 0.01), (f0 + 2, 0.5), (f0 + 30, 1.2)]:
        sm.scale = (sc_, sc_, sc_ * 1.6); sm.keyframe_insert("scale", frame=f)
    return b


def sandbags(x0, x1, y, z0, rows=3):
    sb = mat("Sandbag", (0.32, 0.29, 0.21), rough=0.95)
    for r in range(rows):
        x = x0 + (0.25 if r % 2 else 0)
        while x < x1:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1, location=(x, y, z0 + 0.13 + r * 0.22))
            b = bpy.context.object; b.scale = (0.27, 0.17, 0.12)
            b.data.materials.append(sb); bpy.ops.object.shade_smooth()
            x += 0.52


def planks_wall(x0, x1, y, h=3.0, color=(0.2, 0.13, 0.08)):
    w = mat("Plank", color, rough=0.85)
    x = x0
    i = 0
    while x < x1:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2))
        b = bpy.context.object; b.scale = (0.22, 0.06, h)
        b.data.materials.append(w)
        b.modifiers.new("bev", "BEVEL").width = 0.01
        x += 0.235; i += 1


def stall_door(x, y, w=2.2, h=1.15):
    """마구간 문(가로 판자) — 말의 다리를 가림"""
    wd = mat("Door", (0.24, 0.15, 0.08), rough=0.8)
    for k in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.12 + k * 0.23))
        b = bpy.context.object; b.scale = (w, 0.07, 0.21); b.data.materials.append(wd)
        b.modifiers.new("bev", "BEVEL").width = 0.01
    for dx in (-w / 2, w / 2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x + dx, y, h / 2 + 0.6))
        b = bpy.context.object; b.scale = (0.14, 0.14, h + 1.2); b.data.materials.append(wd)


def lantern(loc, energy=180):
    bpy.ops.object.light_add(type="POINT", location=loc)
    l = bpy.context.object; l.data.energy = energy; l.data.color = (1.0, 0.62, 0.3); l.data.shadow_soft_size = 0.15
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.08, depth=0.18, location=loc)
    g = bpy.context.object; g.data.materials.append(mat("LanternGlass", (1, 0.7, 0.4), emit=(1.0, 0.6, 0.3), emit_strength=25))
    g.visible_shadow = False
    return l


def crutch(loc, lean=0.18):
    """나무 목발 하나"""
    w = mat("CrutchWood", (0.42, 0.28, 0.15), rough=0.6)
    parts = []
    for dx in (-0.06, 0.06):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.018, depth=1.25, location=(loc[0] + dx, loc[1], loc[2] + 0.75))
        parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.02, depth=0.35, location=(loc[0], loc[1], loc[2] + 0.2))
    parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.03, depth=0.2, location=(loc[0], loc[1], loc[2] + 1.38), rotation=(0, math.pi / 2, 0))
    parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.015, depth=0.14, location=(loc[0], loc[1], loc[2] + 0.95), rotation=(0, math.pi / 2, 0))
    parts.append(bpy.context.object)
    root = bpy.data.objects.new("Crutch", None); bpy.context.collection.objects.link(root)
    root.location = loc
    for p in parts:
        p.data.materials.append(w)
        p.parent = root
        p.location = (p.location[0] - loc[0], p.location[1] - loc[1], p.location[2] - loc[2])
    root.rotation_euler = (lean, 0, 0)
    return root


def vest_on(horse_mesh, anchor_off=(0, 0, 0.05)):
    """말 등에 덮은 방탄조끼(올리브색 천)"""
    cloth = mat("Vest", (0.16, 0.18, 0.1), rough=0.9)
    bpy.ops.mesh.primitive_cube_add(size=1)
    v = bpy.context.object
    v.scale = (0.62, 0.62, 0.06)
    v.modifiers.new("sub", "SUBSURF").levels = 2
    sim = v.modifiers.new("bend", "SIMPLE_DEFORM"); sim.deform_method = "BEND"; sim.angle = math.radians(140); sim.deform_axis = "Y"
    v.data.materials.append(cloth)
    _vertex_attach(v, horse_mesh, anchor_off)
    return v


def blanket_chevrons(horse_mesh, side=1):
    """붉은 담요 + 노란 하사 계급장(갈매기 3줄 + 아래 굽은 줄)"""
    red = mat("Blanket", (0.35, 0.03, 0.03), rough=0.8)
    gold = mat("Chevron", (0.95, 0.75, 0.2), rough=0.35, metal=0.6, emit=(1, 0.75, 0.2), emit_strength=0.3)
    bpy.ops.mesh.primitive_cube_add(size=1)
    b = bpy.context.object; b.scale = (0.03, 0.62, 0.45); b.data.materials.append(red)
    _vertex_attach(b, horse_mesh, (side * 0.24, 0.0, -0.22))
    for i in range(3):
        for sgn in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(size=1)
            c = bpy.context.object; c.scale = (0.012, 0.16, 0.025); c.data.materials.append(gold)
            c.rotation_euler = (sgn * math.radians(35), 0, 0)
            _vertex_attach(c, horse_mesh, (side * 0.26, sgn * 0.065, -0.1 - i * 0.07))
    for i in range(3):  # 훈장
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.03, depth=0.01, rotation=(0, math.pi / 2, 0))
        md = bpy.context.object; md.data.materials.append(gold)
        _vertex_attach(md, horse_mesh, (side * 0.26, -0.18 + i * 0.09, -0.36))


def _vertex_attach(obj, horse_mesh, off):
    vs = horse_mesh.data.vertices
    ys = [v.co.y for v in vs]
    ymid = (min(ys) + max(ys)) / 2 + (max(ys) - min(ys)) * 0.06
    top = max(v.co.z for v in vs if abs(v.co.y - ymid) < 0.15)
    idx = min(vs, key=lambda v: (v.co.y - ymid) ** 2 + (v.co.x) ** 2 * 4 + (v.co.z - top) ** 2).index
    obj.parent = horse_mesh
    obj.parent_type = "VERTEX"
    obj.parent_vertices = (idx, 0, 0)
    obj.location = off


def rails(y0, y1, xs=(-3.2, 3.2)):
    """경마장 흰 울타리"""
    wm = mat("Rail", (0.85, 0.85, 0.82), rough=0.5)
    for x in xs:
        y = y0
        while y < y1:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.5))
            p = bpy.context.object; p.scale = (0.08, 0.08, 1.0); p.data.materials.append(wm)
            y += 3.0
        for z in (0.95, 0.55):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, (y0 + y1) / 2, z))
            r = bpy.context.object; r.scale = (0.05, y1 - y0, 0.07); r.data.materials.append(wm)


def follow_front(cam, root, g, f0, f1, ahead=4.0, side=0.8, height=0.6, step=6):
    """카메라를 말 앞쪽(진행 방향)에 두고 같이 움직이며 말 얼굴을 봄"""
    import mathutils
    for f in list(range(f0, f1 + 1, step)) + [f1]:
        bpy.context.scene.frame_set(f)
        mw = root.matrix_world
        fwd = (mw.to_quaternion() @ mathutils.Vector((0, 1, 0)))
        rgt = (mw.to_quaternion() @ mathutils.Vector((1, 0, 0)))
        p = mw.translation + fwd * ahead + rgt * side
        z = (ground_height(g, p.x, p.y) if g else 0) + height
        cam.location = (p.x, p.y, z)
        cam.keyframe_insert("location", frame=f)


def aim_at(cam, obj, off=(0, 0, 1.2)):
    aim = bpy.data.objects.new("Aim", None)
    bpy.context.collection.objects.link(aim)
    aim.parent = obj
    aim.location = off
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO"); tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
    return aim


def dof(cam, obj, fstop=2.8):
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = obj
    cam.data.dof.aperture_fstop = fstop


# ---------- 2편 메러디스 빅토리호 (배·바다·피란민·눈·기뢰) ----------
def ocean(size=600, wave=1.0, choppy=1.2, frames=300, color=(0.008, 0.016, 0.022), res=12, spatial=80):
    """바다 — 블렌더 오션 모디파이어(시간 = 프레임/30)"""
    bpy.ops.mesh.primitive_plane_add(size=size)
    o = bpy.context.object
    o.name = "Ocean"
    m = o.modifiers.new("ocean", "OCEAN")
    m.resolution = res
    m.spatial_size = spatial
    m.wave_scale = wave
    m.choppiness = choppy
    m.repeat_x = m.repeat_y = max(1, int(size / spatial))
    m.size = 1.0
    m.time = 0.0
    m.keyframe_insert("time", frame=1)
    m.time = frames / 30.0
    m.keyframe_insert("time", frame=frames + 1)
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    mt = bpy.data.materials.new("Sea")
    mt.use_nodes = True
    p = mt.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = 0.08
    p.inputs["Specular IOR Level"].default_value = 0.6
    o.data.materials.append(mt)
    bpy.ops.object.shade_smooth()
    return o


def victory_ship(loc=(0, 0, 0), heading=0.0, lit=True, crowd=0, scale=1.0):
    """빅토리급 화물선 (길이 139m · 폭 19m) — 뱃머리가 +Y. crowd>0이면 갑판에 피란민"""
    import bmesh
    L, B, D = 139 * scale, 19 * scale, 11 * scale
    root = bpy.data.objects.new("Ship", None)
    bpy.context.collection.objects.link(root)
    hull_m = mat("Hull", (0.13, 0.14, 0.15), rough=0.55, metal=0.3)
    deck_m = mat("Deck", (0.14, 0.11, 0.08), rough=0.85)
    sup_m = mat("Super", (0.32, 0.33, 0.33), rough=0.6)
    win_m = mat("Window", (1, 0.8, 0.5), emit=(1.0, 0.75, 0.45), emit_strength=6 if lit else 0)
    # 선체: 단면을 늘어놓아 뱃머리는 뾰족·위로 들리게, 고물은 둥글게
    bm = bmesh.new()
    rings = []
    n = 24
    for i in range(n + 1):
        t = i / n  # 0 = 고물, 1 = 뱃머리
        y = (t - 0.5) * L
        if t > 0.78:
            w = B / 2 * max(0.04, 1 - ((t - 0.78) / 0.22) ** 1.6)
            y += (t - 0.78) / 0.22 * 4 * scale
        elif t < 0.08:
            w = B / 2 * (0.75 + 0.25 * t / 0.08)
        else:
            w = B / 2
        sheer = (max(0, t - 0.7) * 6 + max(0, 0.15 - t) * 6) * scale
        ring = [bm.verts.new((-w, y, -D * 0.6)), bm.verts.new((-w * 1.0, y, D * 0.4 + sheer)),
                bm.verts.new((w * 1.0, y, D * 0.4 + sheer)), bm.verts.new((w, y, -D * 0.6))]
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    me = bpy.data.meshes.new("HullMesh")
    bm.to_mesh(me)
    hull = bpy.data.objects.new("Hull", me)
    bpy.context.collection.objects.link(hull)
    hull.data.materials.append(hull_m)
    hull.parent = root
    # 갑판
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.02 * L, D * 0.4 + 0.05))
    deck = bpy.context.object
    deck.scale = (B * 0.96, L * 0.8, 1)
    deck.data.materials.append(deck_m)
    deck.parent = root

    def box(x, y, z, sx, sy, sz, m_):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
        o = bpy.context.object
        o.scale = (sx, sy, sz)
        o.data.materials.append(m_)
        o.parent = root
        return o
    top = D * 0.4
    # 가운데 선교(조타실)·굴뚝
    box(0, -0.05 * L, top + 4 * scale, B * 0.8, 18 * scale, 8 * scale, sup_m)
    box(0, -0.03 * L, top + 9.5 * scale, B * 0.6, 8 * scale, 3 * scale, sup_m)
    for wx in range(-3, 4):
        box(wx * 2.2 * scale, -0.03 * L + 4.05 * scale, top + 9.8 * scale, 1.4 * scale, 0.1, 1.2 * scale, win_m)
    for wx in range(-4, 5):
        box(wx * 1.9 * scale, -0.05 * L + 9.05 * scale, top + 5.0 * scale, 1.1 * scale, 0.1, 0.9 * scale, win_m)
    bpy.ops.mesh.primitive_cylinder_add(radius=2.2 * scale, depth=9 * scale, location=(0, -0.11 * L, top + 12 * scale))
    f = bpy.context.object
    f.data.materials.append(mat("Funnel", (0.08, 0.08, 0.08), rough=0.5))
    f.parent = root
    # 화물창 덮개 5개 + 기둥(마스트)·붐
    for y in (0.36, 0.24, 0.12, -0.24, -0.34):
        box(0, y * L, top + 0.7 * scale, B * 0.45, 9 * scale, 1.4 * scale, deck_m)
    pole_m = mat("Mast", (0.25, 0.25, 0.24), rough=0.5, metal=0.4)
    for y in (0.3, 0.18, -0.29):
        for sx in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.35 * scale, depth=14 * scale,
                                                location=(sx * 3 * scale, y * L, top + 7 * scale))
            c = bpy.context.object
            c.data.materials.append(pole_m)
            c.parent = root
    # 돛대 꼭대기 불빛
    if lit:
        bpy.ops.object.light_add(type="POINT", location=(0, -0.03 * L, top + 14 * scale))
        l_ = bpy.context.object
        l_.data.energy = 3000 * scale
        l_.data.color = (1.0, 0.8, 0.55)
        l_.parent = root
    if crowd:
        crowd_on(deck, crowd)
    if lit:  # 갑판을 비추는 작업등 (피란민이 보이게)
        for y in (0.3, 0.12, -0.25):
            bpy.ops.object.light_add(type="AREA", location=(0, y * L, top + 12 * scale))
            a = bpy.context.object
            a.data.energy = 2500 * scale
            a.data.size = 14 * scale
            a.data.color = (1.0, 0.82, 0.6)
            a.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, heading)
    return root, deck


def _people_collection():
    """피란민 모양 4가지 (흰 옷·검은 겉옷·봇짐 진 사람·갈색 옷) — 인스턴스로 수천 명을 가볍게"""
    col = bpy.data.collections.get("People")
    if col:
        return col
    col = bpy.data.collections.new("People")
    bpy.context.scene.collection.children.link(col)
    colors = [(0.55, 0.53, 0.48), (0.08, 0.08, 0.09), (0.22, 0.18, 0.14), (0.4, 0.36, 0.3)]
    skin = mat("Skin", (0.45, 0.32, 0.24), rough=0.7)
    for i, c in enumerate(colors):
        cm = mat(f"Cloth{i}", c, rough=0.9)
        objs = []
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22, depth=1.35, location=(0, 0, 0.68))
        objs.append(bpy.context.object); objs[-1].data.materials.append(cm)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.13, location=(0, 0, 1.48))
        objs.append(bpy.context.object); objs[-1].data.materials.append(skin)
        if i == 2:
            bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0, -0.22, 1.0))
            objs.append(bpy.context.object); objs[-1].data.materials.append(mat("Bundle", (0.6, 0.55, 0.42), rough=0.9))
        if i == 0:  # 머릿수건
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.15, location=(0, 0, 1.52))
            objs.append(bpy.context.object); objs[-1].scale = (1, 1, 0.6); objs[-1].data.materials.append(cm)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        person = bpy.context.object
        person.name = f"Person{i}"
        for c_ in list(person.users_collection):
            c_.objects.unlink(person)
        col.objects.link(person)
    # 원본 묶음은 화면에 안 보이게 (인스턴스만 보임)
    lc = bpy.context.view_layer.layer_collection.children[col.name]
    lc.exclude = True
    return col


def crowd_on(surface, count=3000, seed=1, scale=1.0):
    """표면 위에 피란민을 빽빽이 세움 (털 파티클 + 인스턴스, 결정론적)"""
    col = _people_collection()
    ps = surface.modifiers.new("crowd", "PARTICLE_SYSTEM").particle_system
    ps.seed = seed
    st = ps.settings
    st.type = "HAIR"
    st.count = count
    st.hair_length = 1.0
    st.use_advanced_hair = True
    st.render_type = "COLLECTION"
    st.instance_collection = col
    st.use_collection_pick_random = True
    st.particle_size = 1.35 * scale
    st.size_random = 0.25
    st.use_rotations = True
    st.rotation_mode = "NONE"  # 사람이 똑바로 서게 (GLOB_Z 등은 눕혀 버림)
    st.phase_factor_random = 0.0
    st.distribution = "JIT"
    st.emit_from = "FACE"
    return ps


def snow(center=(0, 0, 0), size=(40, 40, 30), n=2500, frames=300, speed=1.2, seed=3):
    """내리는 눈 — 작은 점들이 담긴 물체 두 개를 위아래로 이어 붙여 아래로 흘려 보냄 (반복, 결정론적)"""
    import random
    import bmesh
    rnd = random.Random(seed)
    m_ = mat("Snow", (1, 1, 1), rough=0.5, emit=(0.9, 0.93, 1.0), emit_strength=0.6)
    out = []
    for k in range(2):
        bm = bmesh.new()
        for i in range(n):
            x, y, z = rnd.uniform(-size[0] / 2, size[0] / 2), rnd.uniform(-size[1] / 2, size[1] / 2), rnd.uniform(0, size[2])
            r = rnd.uniform(0.025, 0.06)
            bmesh.ops.create_icosphere(bm, subdivisions=0, radius=r,
                                       matrix=__import__("mathutils").Matrix.Translation((x, y, z)))
        me = bpy.data.meshes.new("SnowMesh")
        bm.to_mesh(me)
        o = bpy.data.objects.new("Snow", me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(m_)
        o.visible_shadow = False
        fall = speed * frames / 30
        z0 = center[2] + k * size[2]
        o.location = (center[0], center[1], z0)
        o.keyframe_insert("location", frame=1)
        o.location = (center[0] + fall * 0.15, center[1], z0 - fall)
        o.keyframe_insert("location", frame=frames)
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        out.append(o)
    return out


def sea_mine(loc, scale=1.0):
    """떠 있는 기뢰 — 뿔 달린 쇠공"""
    m_ = mat("Mine", (0.06, 0.06, 0.055), rough=0.45, metal=0.8)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6 * scale, location=loc)
    b = bpy.context.object
    b.data.materials.append(m_)
    bpy.ops.object.shade_smooth()
    import mathutils
    for d in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0.7, 0.7, 0.3), (-0.7, 0.7, 0.3), (0.7, -0.7, 0.3), (-0.7, -0.7, 0.3)]:
        v = mathutils.Vector(d).normalized()
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.06 * scale, depth=0.35 * scale,
                                            location=mathutils.Vector(loc) + v * 0.68 * scale)
        h = bpy.context.object
        h.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
        h.data.materials.append(m_)
        h.parent = b
        h.matrix_parent_inverse = b.matrix_world.inverted()
    # 물결 따라 살짝 흔들림
    for f, z in [(1, 0), (45, 0.25), (90, 0), (135, 0.25), (180, 0), (225, 0.25), (270, 0)]:
        b.location = (loc[0], loc[1], loc[2] + z * scale)
        b.keyframe_insert("location", frame=f)
    return b


def searchlight(loc, target, energy=60000, color=(0.9, 0.95, 1.0), size_deg=8):
    import mathutils
    bpy.ops.object.light_add(type="SPOT", location=loc)
    s = bpy.context.object
    s.data.energy = energy
    s.data.color = color
    s.data.spot_size = math.radians(size_deg)
    s.data.spot_blend = 0.4
    d = mathutils.Vector(target) - mathutils.Vector(loc)
    s.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return s


def bundle(loc, color=(0.85, 0.82, 0.74)):
    """포대기에 싸인 아기"""
    cloth = mat("Swaddle", color, rough=0.95)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.18, location=loc)
    b = bpy.context.object
    b.scale = (1.0, 1.7, 0.75)
    b.data.materials.append(cloth)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.075, location=(loc[0], loc[1] + 0.26, loc[2] + 0.06))
    h = bpy.context.object
    h.data.materials.append(mat("BabySkin", (0.62, 0.45, 0.36), rough=0.6))
    bpy.ops.object.shade_smooth()
    return b
