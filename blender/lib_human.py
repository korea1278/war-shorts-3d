"""사람 모델 (무료·직접 생성) — 뼈대(아마추어) + 스킨 모디파이어로 매끈한 몸, 머리·얼굴·모자·외투·소총은 뼈에 붙임.

- 키 약 1.75m, 앞 = -Y (카메라 쪽을 보게 하려면 몸 전체를 돌림)
- 자세는 뼈 회전으로: pose(h, "stand"|"walk_a"|"walk_b"|"wave"|"aim"|"crouch"|"kick"|"hand_out"|"carry"|"kneel"|"sing", frame)
- 군복: "uk"(카키 + 챙 달린 천 모자, 1914 영국군) · "de"(회녹색 + 뾰족 투구, 1914 독일군)
"""
import math

import bpy
from mathutils import Matrix, Vector

import lib

# 뼈대 (이름, 머리, 꼬리, 부모)
BONES = [
    ("root", (0, 0, 0.92), (0, 0, 1.05), None),
    ("spine", (0, 0, 1.05), (0, 0, 1.42), "root"),
    ("neck", (0, 0, 1.42), (0, 0, 1.56), "spine"),
    ("head", (0, 0, 1.56), (0, 0, 1.78), "neck"),
]
for s, sx in (("L", 1), ("R", -1)):
    BONES += [
        (f"shoulder.{s}", (0.04 * sx, 0, 1.40), (0.19 * sx, 0, 1.42), "spine"),
        (f"upper_arm.{s}", (0.19 * sx, 0, 1.42), (0.22 * sx, 0.01, 1.14), f"shoulder.{s}"),
        (f"forearm.{s}", (0.22 * sx, 0.01, 1.14), (0.24 * sx, -0.02, 0.89), f"upper_arm.{s}"),
        (f"hand.{s}", (0.24 * sx, -0.02, 0.89), (0.245 * sx, -0.03, 0.80), f"forearm.{s}"),
        (f"thigh.{s}", (0.10 * sx, 0, 0.92), (0.105 * sx, 0.0, 0.50), "root"),
        (f"shin.{s}", (0.105 * sx, 0.0, 0.50), (0.11 * sx, 0.02, 0.08), f"thigh.{s}"),
        (f"foot.{s}", (0.11 * sx, 0.02, 0.08), (0.11 * sx, -0.13, 0.03), f"shin.{s}"),
    ]

# 스킨 뼈대 꼭짓점: (위치, 굵기 x, 굵기 y, 붙는 뼈)
def _skel():
    v = [((0, 0, 0.90), 0.15, 0.11, "root"),
         ((0, 0, 1.05), 0.14, 0.10, "spine"),
         ((0, 0, 1.30), 0.17, 0.11, "spine"),
         ((0, 0, 1.43), 0.16, 0.10, "spine"),
         ((0, 0, 1.53), 0.055, 0.055, "neck")]
    e = [(0, 1), (1, 2), (2, 3), (3, 4)]
    for sx, s in ((1, "L"), (-1, "R")):
        b = len(v)
        v += [((0.19 * sx, 0, 1.42), 0.06, 0.06, f"shoulder.{s}"),
              ((0.22 * sx, 0.01, 1.14), 0.045, 0.045, f"upper_arm.{s}"),
              ((0.24 * sx, -0.02, 0.89), 0.037, 0.035, f"forearm.{s}"),
              ((0.245 * sx, -0.03, 0.81), 0.04, 0.022, f"hand.{s}"),
              ((0.10 * sx, 0, 0.88), 0.085, 0.085, "root"),
              ((0.105 * sx, 0.0, 0.50), 0.058, 0.06, f"thigh.{s}"),
              ((0.11 * sx, 0.02, 0.10), 0.045, 0.05, f"shin.{s}"),
              ((0.11 * sx, -0.12, 0.04), 0.04, 0.035, f"foot.{s}")]
        e += [(3, b), (b, b + 1), (b + 1, b + 2), (b + 2, b + 3), (0, b + 4), (b + 4, b + 5), (b + 5, b + 6), (b + 6, b + 7)]
    return v, e


UNIFORM = {"uk": (0.42, 0.37, 0.22), "de": (0.33, 0.36, 0.33), "jp": (0.36, 0.34, 0.2), "civ": (0.3, 0.35, 0.45), "ukcdo": (0.4, 0.36, 0.22), "de2": (0.34, 0.37, 0.34), "fr": (0.13, 0.19, 0.42), "drv": (0.12, 0.12, 0.15), "pl": (0.4, 0.34, 0.2)}


def _mat(name, col, rough=0.8, emit=None, es=0.0):
    return lib.mat(name, col, rough=rough, emit=emit, emit_strength=es) if emit else lib.mat(name, col, rough=rough)


def human(name, side="uk", loc=(0, 0, 0), rot_z=0.0, skin=(0.78, 0.58, 0.45), rifle=False, coat=True, cloth=None,
          hair=(0.05, 0.04, 0.03), backpack=False, lod=2):
    """side: uk(1914 영국)·de(1914 독일)·jp(2차대전 일본군 전투모)·civ(민간인, 모자 없이 머리카락)
    cloth: 옷 색 직접 지정 · backpack: 등짐"""
    """사람 한 명. 돌려받는 것: 아마추어 오브젝트(위치·회전은 이것으로)"""
    arm_d = bpy.data.armatures.new(name + "Rig")
    arm = bpy.data.objects.new(name, arm_d)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for bn, h, t, par in BONES:
        b = arm_d.edit_bones.new(bn)
        b.head, b.tail = h, t
        if par:
            b.parent = eb[par]
            b.use_connect = False
        eb[bn] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"

    # 몸 (스킨 모디파이어)
    verts, edges = _skel()
    me = bpy.data.meshes.new(name + "Body")
    me.from_pydata([p for p, *_ in verts], edges, [])
    body = bpy.data.objects.new(name + "Body", me)
    bpy.context.collection.objects.link(body)
    groups = {}
    for i, (_, _, _, bn) in enumerate(verts):
        g = groups.get(bn) or body.vertex_groups.new(name=bn)
        groups[bn] = g
        g.add([i], 1.0, "REPLACE")
    am = body.modifiers.new("arm", "ARMATURE")
    am.object = arm
    sk = body.modifiers.new("skin", "SKIN")
    sk.use_smooth_shade = True
    for i, (_, rx, ry, _) in enumerate(verts):
        me.skin_vertices[0].data[i].radius = (rx, ry)
    me.skin_vertices[0].data[0].use_root = True
    sub = body.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = lod  # 군중은 1로 가볍게
    uni = _mat(name + "Uniform", cloth or UNIFORM[side], 0.85)
    body.data.materials.append(uni)
    body.parent = arm

    skin_m = _mat(name + "Skin", skin, 0.6)
    dark = _mat(name + "Dark", (0.06, 0.05, 0.04), 0.7)
    # 머리 + 얼굴 (눈·코·귀) — 앞 = -Y
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(0, 0, 1.66))
    hd = bpy.context.object
    hd.name = name + "Head"
    hd.scale = (0.92, 1.0, 1.12)
    hd.data.materials.append(skin_m)
    bpy.ops.object.shade_smooth()
    face = [hd]
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.013, location=(0.035 * sx, -0.088, 1.685))
        face.append(bpy.context.object)
        face[-1].data.materials.append(dark)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(0.093 * sx, -0.005, 1.665))
        face.append(bpy.context.object)
        face[-1].scale = (0.5, 1, 1.3)
        face[-1].data.materials.append(skin_m)
        # 눈썹
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.036 * sx, -0.093, 1.712))
        face.append(bpy.context.object)
        face[-1].scale = (0.03, 0.008, 0.007)
        face[-1].data.materials.append(dark)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.016, depth=0.035, location=(0, -0.105, 1.655),
                                    rotation=(math.radians(-80), 0, 0))
    face.append(bpy.context.object)
    face[-1].data.materials.append(skin_m)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.093, 1.615))  # 입
    face.append(bpy.context.object)
    face[-1].scale = (0.035, 0.006, 0.006)
    face[-1].data.materials.append(_mat(name + "Lip", (0.45, 0.22, 0.2), 0.6))
    if side in ("uk", "ukcdo"):  # 콧수염
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.097, 1.632))
        face.append(bpy.context.object)
        face[-1].scale = (0.05, 0.01, 0.012)
        face[-1].data.materials.append(_mat(name + "Hair", (0.25, 0.16, 0.08), 0.8))
    # 모자
    if side == "uk":  # 챙 달린 천 모자
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.105, depth=0.07, location=(0, 0, 1.76))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 1.08, 1)
        face[-1].data.materials.append(uni)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.075, depth=0.012, location=(0, -0.085, 1.735))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 0.6, 1)
        face[-1].data.materials.append(dark)
    elif side == "jp":  # 전투모(천 모자 + 짧은 챙 + 뒷목 가리개)
        cap = _mat(name + "Cap", (0.4, 0.38, 0.23), 0.9)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.108, location=(0, 0.005, 1.715))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 1.08, 0.72)
        face[-1].data.materials.append(cap)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=0.01, location=(0, -0.095, 1.69))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 0.55, 1)
        face[-1].data.materials.append(cap)
        for sx in (-1, 0, 1):  # 뒷목 가리개 천 자락
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0.06 * sx, 0.075, 1.6))
            face.append(bpy.context.object)
            face[-1].scale = (0.06, 0.008, 0.12)
            face[-1].rotation_euler = (math.radians(-12), 0, math.radians(30 * sx))
            face[-1].data.materials.append(cap)
    elif side == "ukcdo":  # 2차대전 영국 코만도: 초록 베레모(왼쪽으로 기울임)
        beret = _mat(name + "Beret", (0.08, 0.2, 0.08), 0.9)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.115, location=(0.025, 0.0, 1.74))
        face.append(bpy.context.object)
        face[-1].scale = (1.05, 1.0, 0.42)
        face[-1].rotation_euler = (0, math.radians(-14), 0)
        face[-1].data.materials.append(beret)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.098, minor_radius=0.012, location=(0, 0, 1.71))
        face.append(bpy.context.object)
        face[-1].data.materials.append(_mat(name + "Band", (0.1, 0.08, 0.05), 0.7))
    elif side == "de2":  # 2차대전 독일군 철모(M35: 둥근 머리 + 귀·목을 덮는 챙)
        helm = _mat(name + "Helm", (0.26, 0.28, 0.25), 0.5)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.125, location=(0, 0.005, 1.7))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 1.08, 0.85)
        face[-1].data.materials.append(helm)
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.15, radius2=0.12, depth=0.08, location=(0, 0.01, 1.64),
                                        end_fill_type="NOTHING")
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 1.08, 1)
        face[-1].data.materials.append(helm)
    elif side == "civ":  # 모자 없이 머리카락
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.104, location=(0, 0.012, 1.69))
        face.append(bpy.context.object)
        face[-1].scale = (0.96, 1.04, 0.95)
        face[-1].data.materials.append(_mat(name + "HairM", hair, 0.7))
    else:  # 뾰족 투구 (천 덮개)
        cover = _mat(name + "Cover", (0.5, 0.48, 0.4), 0.85)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, location=(0, 0.0, 1.71))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 1.1, 0.78)
        face[-1].data.materials.append(cover)
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.022, depth=0.07, location=(0, 0, 1.825))
        face.append(bpy.context.object)
        face[-1].data.materials.append(cover)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.08, depth=0.01, location=(0, -0.08, 1.665))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 0.55, 1)
        face[-1].data.materials.append(dark)
    if side == "fr":  # 1914 프랑스 보병 케피(붉은 윗면 + 남색 띠 + 검은 챙)
        red = _mat(name + "KepiRed", (0.62, 0.05, 0.05), 0.8)
        navy = _mat(name + "KepiBand", (0.1, 0.12, 0.3), 0.8)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.1, depth=0.05, location=(0, 0.0, 1.745))
        face.append(bpy.context.object)
        face[-1].data.materials.append(navy)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.092, depth=0.075, location=(0, 0.01, 1.805))
        face.append(bpy.context.object)
        face[-1].rotation_euler.x = math.radians(-8)
        face[-1].data.materials.append(red)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=0.01, location=(0, -0.09, 1.73))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 0.55, 1)
        face[-1].rotation_euler.x = math.radians(12)
        face[-1].data.materials.append(dark)
    elif side == "pl":  # 2차대전 폴란드 2군단(영국식 전투복) — 접시 모양 브로디 철모
        hm = _mat(name + "Brodie", (0.28, 0.3, 0.2), 0.7)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(0, 0.0, 1.76))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 1.05, 0.55)
        face[-1].data.materials.append(hm)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.19, depth=0.012, location=(0, 0.0, 1.745))
        face.append(bpy.context.object)
        face[-1].data.materials.append(hm)
    elif side == "drv":  # 1914 택시 기사 챙 모자
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.108, depth=0.06, location=(0, 0.005, 1.765))
        face.append(bpy.context.object)
        face[-1].data.materials.append(_mat(name + "DrvCap", (0.06, 0.06, 0.07), 0.6))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.075, depth=0.01, location=(0, -0.09, 1.74))
        face.append(bpy.context.object)
        face[-1].scale = (1.0, 0.55, 1)
        face[-1].data.materials.append(dark)
    for o in face:
        _bone_attach(o, arm, "head")
    # 외투 자락 (허리~무릎, 엉덩이 뼈에)
    if backpack:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.16, 1.22))
        bp = bpy.context.object
        bp.scale = (0.26, 0.14, 0.36)
        bp.data.materials.append(_mat(name + "Pack", (0.55, 0.22, 0.12), 0.8))
        _bone_attach(bp, arm, "spine")
    if coat:
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.2, radius2=0.15, depth=0.36, location=(0, 0.0, 0.76),
                                        end_fill_type="NOTHING")
        skirt = bpy.context.object
        skirt.scale = (1.0, 0.8, 1)
        skirt.data.materials.append(uni)
        sol = skirt.modifiers.new("t", "SOLIDIFY")
        sol.thickness = 0.015
        _bone_attach(skirt, arm, "root")
        # 허리띠
        bpy.ops.mesh.primitive_torus_add(major_radius=0.15, minor_radius=0.018, location=(0, 0, 1.0))
        belt = bpy.context.object
        belt.scale = (1.0, 0.78, 1)
        belt.data.materials.append(_mat(name + "Belt", (0.22, 0.16, 0.09) if side == "uk" else (0.08, 0.07, 0.06), 0.6))
        _bone_attach(belt, arm, "spine")
    if side == "fr":  # 붉은 바지 (외투 자락 아래로 보이는 허벅지)
        red_t = _mat(name + "Garance", (0.6, 0.06, 0.05), 0.85)
        for s_, sx in (("L", 1), ("R", -1)):
            bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.068, depth=0.3, location=(0.105 * sx, 0.005, 0.42))
            tr = bpy.context.object
            tr.data.materials.append(red_t)
            _bone_attach(tr, arm, f"thigh.{s_}")
    # 장화
    for s, sx in (("L", 1), ("R", -1)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.05, depth=0.26, location=(0.11 * sx, 0.01, 0.18))
        bt = bpy.context.object
        bt.data.materials.append(dark if side in ("de", "drv") else _mat(name + "Puttee", (0.3, 0.2, 0.1) if side == "fr" else (0.36, 0.31, 0.19), 0.9))
        _bone_attach(bt, arm, f"shin.{s}")
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(0.11 * sx, -0.06, 0.035))
        sh = bpy.context.object
        sh.scale = (0.9, 1.8, 0.6)
        sh.data.materials.append(dark)
        _bone_attach(sh, arm, f"foot.{s}")
        # 손
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(0.245 * sx, -0.03, 0.82))
        hn = bpy.context.object
        hn.scale = (0.8, 0.6, 1.2)
        hn.data.materials.append(skin_m)
        _bone_attach(hn, arm, f"hand.{s}")
    if rifle:
        arm["rifle"] = ",".join(_rifle(name, arm))
    arm.location = loc
    arm.rotation_euler = (0, 0, rot_z)
    return arm


def _bone_attach(o, arm, bone):
    """o(월드 좌표에 만들어 둔 것)를 뼈에 붙여 함께 움직이게"""
    bpy.context.view_layer.update()
    o.parent = arm
    o.parent_type = "BONE"
    o.parent_bone = bone
    bl = arm.data.bones[bone]
    o.matrix_parent_inverse = (arm.matrix_world @ bl.matrix_local @ Matrix.Translation((0, bl.length, 0))).inverted()


def _rifle(name, arm):
    wood = _mat(name + "Wood", (0.32, 0.18, 0.08), 0.6)
    steel = _mat(name + "Steel", (0.12, 0.12, 0.13), 0.35)
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.25, -0.03, 0.62))
    st = bpy.context.object
    st.scale = (0.03, 0.05, 0.75)
    st.data.materials.append(wood)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.009, depth=0.45, location=(0.25, -0.03, 1.2))
    br = bpy.context.object
    br.data.materials.append(steel)
    for o in (st, br):
        _bone_attach(o, arm, "hand.L")
        parts.append(o)
    return [p.name for p in parts]


def rifle_parts(arm):
    v = arm.get("rifle", "")
    return [n for n in v.split(",") if n]


# 자세 (뼈 회전, 도) — x: 앞뒤로 흔들기(양수 = 앞으로 듦), z: 옆으로 벌리기
POSES = {
    "stand": {},
    "walk_a": {"thigh.L": (-28, 0, 0), "shin.L": (12, 0, 0), "thigh.R": (22, 0, 0), "shin.R": (28, 0, 0),
               "upper_arm.L": (25, 0, 0), "upper_arm.R": (-25, 0, 0), "forearm.L": (-20, 0, 0), "forearm.R": (-20, 0, 0)},
    "walk_b": {"thigh.L": (22, 0, 0), "shin.L": (28, 0, 0), "thigh.R": (-28, 0, 0), "shin.R": (12, 0, 0),
               "upper_arm.L": (-25, 0, 0), "upper_arm.R": (25, 0, 0), "forearm.L": (-20, 0, 0), "forearm.R": (-20, 0, 0)},
    "wave": {"upper_arm.R": (0, 0, -150), "forearm.R": (0, 0, -20)},
    "hand_out": {"upper_arm.R": (-70, 0, 0), "forearm.R": (-10, 0, 0)},
    "aim": {"upper_arm.L": (-80, 0, 0), "forearm.L": (-10, 0, 0), "upper_arm.R": (-75, 0, 25), "forearm.R": (-70, 0, 0),
            "head": (8, 0, 0)},
    "crouch": {"root": (0, 0, 0), "spine": (25, 0, 0), "thigh.L": (-80, 0, 0), "shin.L": (110, 0, 0),
               "thigh.R": (-80, 0, 0), "shin.R": (110, 0, 0), "upper_arm.L": (-40, 0, 0), "upper_arm.R": (-40, 0, 0)},
    "kick": {"thigh.R": (-55, 0, 0), "shin.R": (10, 0, 0), "thigh.L": (8, 0, 0), "upper_arm.L": (-20, 0, 35),
             "upper_arm.R": (20, 0, -35), "spine": (8, 0, 0)},
    "carry": {"upper_arm.L": (-45, 0, 0), "forearm.L": (-60, 0, 0), "upper_arm.R": (-45, 0, 0), "forearm.R": (-60, 0, 0)},
    "sing": {"head": (-14, 0, 0), "upper_arm.L": (-10, 0, 8), "upper_arm.R": (-10, 0, -8)},
    "read": {"upper_arm.L": (-50, 0, 0), "forearm.L": (-55, 0, 0), "upper_arm.R": (-50, 0, 0), "forearm.R": (-55, 0, 0),
             "head": (14, 0, 0)},
    "hands_up": {"upper_arm.L": (0, 0, 150), "upper_arm.R": (0, 0, -150), "forearm.L": (0, 0, 15), "forearm.R": (0, 0, -15)},
    "sit": {"thigh.L": (-85, 0, 0), "shin.L": (85, 0, 0), "thigh.R": (-85, 0, 0), "shin.R": (85, 0, 0),
            "upper_arm.L": (-30, 0, 0), "forearm.L": (-40, 0, 0), "upper_arm.R": (-30, 0, 0), "forearm.R": (-40, 0, 0)},
    "drive": {"thigh.L": (-85, 0, 0), "shin.L": (85, 0, 0), "thigh.R": (-85, 0, 0), "shin.R": (85, 0, 0),
              "upper_arm.L": (-55, 0, 0), "forearm.L": (-45, 0, 0), "upper_arm.R": (-55, 0, 0), "forearm.R": (-45, 0, 0)},
    "kneel": {"thigh.L": (-90, 0, 0), "shin.L": (90, 0, 0), "thigh.R": (0, 0, 0), "shin.R": (90, 0, 0)},
}
DROP = {"crouch": -0.42, "kneel": -0.45, "sit": -0.42, "drive": -0.42}  # 자세에 따라 몸 전체를 내려 발이 땅에 닿게


def pose(arm, name, frame, extra=None):
    p = dict(POSES[name])
    p.update(extra or {})
    for pb in arm.pose.bones:
        r = p.get(pb.name, (0, 0, 0))
        pb.rotation_euler = tuple(math.radians(a) for a in r)
        pb.keyframe_insert("rotation_euler", frame=frame)
    root = arm.pose.bones["root"]
    root.location = (0, DROP.get(name, 0.0), 0)  # 뼈 좌표계 y = 세계 z
    root.keyframe_insert("location", frame=frame)


def walk(arm, a, b, f0, f1, step=10):
    """a → b로 걸어감 (몸은 진행 방향을 봄)"""
    a, b = Vector(a), Vector(b)
    d = b - a
    arm.rotation_euler.z = math.atan2(d.x, -d.y)
    arm.keyframe_insert("rotation_euler", frame=f0)
    arm.location = a
    arm.keyframe_insert("location", frame=f0)
    k = 0
    for f in range(f0, f1 + 1, step):
        pose(arm, "walk_a" if k % 2 == 0 else "walk_b", f)
        k += 1
    pose(arm, "stand", f1 + 4)
    arm.location = b
    arm.keyframe_insert("location", frame=f1)
