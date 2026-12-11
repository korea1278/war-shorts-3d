"""북극 위에서 내려다본 3D 세계지도(방위 등거리 투영)와 설명용 도구.

3편 원칙 (2026-12-09 사용자 지시): 장식용 물체 금지. 모든 물체·움직임은
 (1) 크기·수치 비교  (2) 위치·경로·방향  (3) 원인→결과·구조 중 하나를 설명해야 한다.
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Vector

import lib

R = 40.0          # 적도(위도 0)까지 반지름(m)
ROT = 0.0         # 지도 회전(라디안) — set_rotation()으로 정함
SOVIET = {"643", "804", "112", "398", "860", "795", "417", "762", "268", "051", "031", "498", "440", "428", "233",
          "51", "31"}
USA = {"840"}


def proj(lon, lat, z=0.0):
    r = (90.0 - lat) / 90.0 * R
    a = math.radians(lon) + ROT
    return Vector((r * math.sin(a), -r * math.cos(a), z))


def set_rotation(from_ll, to_ll):
    """from→to 방향이 화면 위쪽(+Y)을 향하도록 지도 회전"""
    global ROT
    ROT = 0.0
    a, b = proj(*from_ll), proj(*to_ll)
    ang = math.atan2(b.y - a.y, b.x - a.x)
    ROT = math.pi / 2 - ang
    # 회전은 원점(북극) 기준이므로 proj에 더해 주면 됨 (각도 = 경도 + ROT)


def build_map(highlight=None):
    """나라 판(두께 0.25m) — 미국 파랑, 소련 빨강, 나머지 어두운 회색. 바다는 짙은 남색 원판"""
    highlight = highlight or {}
    data = json.load(open(os.path.join(lib.ASSETS, "geo", "world110_north.json")))
    mats = {
        "usa": lib.mat("MapUSA", (0.08, 0.25, 0.75), rough=0.6),
        "ussr": lib.mat("MapUSSR", (0.6, 0.06, 0.05), rough=0.6),
        "other": lib.mat("MapLand", (0.16, 0.17, 0.18), rough=0.8),
    }
    objs = {}
    for f in data["features"]:
        fid = str(f.get("id"))
        kind = "usa" if fid in USA else "ussr" if fid in SOVIET else "other"
        bm = bmesh.new()
        for poly in f["geometry"]["coordinates"]:
            ring = poly[0]
            if len(ring) < 4:
                continue
            vs = [bm.verts.new(proj(lon, max(-40, lat))) for lon, lat in ring[:-1]]
            try:
                bm.faces.new(vs)
            except ValueError:
                pass
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        if not bm.faces:
            bm.free()
            continue
        ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
            v.co.z += 0.25
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(f"C_{fid}")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(f"Country_{fid}", me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(mats[kind])
        objs[fid] = o
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=R * 1.45, depth=0.2, location=(0, 0, -0.1))
    sea = bpy.context.object
    sea.name = "Sea"
    sea.data.materials.append(lib.mat("MapSea", (0.01, 0.025, 0.05), rough=0.4))
    # 위도선 30·60도 (위치 읽기 도움)
    grid = lib.mat("Grid", (0.2, 0.3, 0.45), emit=(0.25, 0.4, 0.7), emit_strength=0.6)
    for lat in (30, 60):
        bpy.ops.mesh.primitive_torus_add(major_radius=(90 - lat) / 90 * R, minor_radius=0.04, major_segments=128,
                                         minor_segments=4, location=(0, 0, 0.02))
        bpy.context.object.data.materials.append(grid)
    return objs, mats


def emit_mat(name, color, strength=6.0):
    return lib.mat(name, color, rough=0.5, emit=color, emit_strength=strength)


def arc(p0, p1, height, name, mat_, width=0.18, points=48):
    """두 점을 잇는 포물선 궤적 (커브) — bevel_factor_end로 그려지는 순간을 키프레임"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(points - 1)
    for i in range(points):
        t = i / (points - 1)
        p = p0.lerp(p1, t)
        sp.points[i].co = (p.x, p.y, p.z + 4 * height * t * (1 - t), 1)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat_)
    return o


def arcs_bundle(pairs, height_k, name, mat_, width=0.05):
    """여러 궤적을 한 물체로 (수백 발 비교용 — 가볍게)"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    for p0, p1 in pairs:
        sp = cu.splines.new("POLY")
        n = 24
        sp.points.add(n - 1)
        h = (p1 - p0).length * height_k
        for i in range(n):
            t = i / (n - 1)
            p = p0.lerp(p1, t)
            sp.points[i].co = (p.x, p.y, p.z + 4 * h * t * (1 - t), 1)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat_)
    return o


def draw_on(curve_obj, f_start, f_end):
    """f_start에 0에서 시작해 f_end에 끝까지 그려짐 (그 전에는 안 보임)"""
    cu = curve_obj.data
    cu.bevel_factor_end = 0.0
    cu.keyframe_insert("bevel_factor_end", frame=max(0, f_start - 1))
    cu.keyframe_insert("bevel_factor_end", frame=f_start)
    cu.bevel_factor_end = 1.0
    cu.keyframe_insert("bevel_factor_end", frame=f_end)


def fade(obj, mat_, f, to_strength, frames=8):
    """재질 발광 세기를 f부터 frames 동안 바꿈 (강조·약화)"""
    p = mat_.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    p.keyframe_insert("default_value", frame=f)
    p.default_value = to_strength
    p.keyframe_insert("default_value", frame=f + frames)


def recolor(mat_, f, color, frames=8):
    pb = mat_.node_tree.nodes["Principled BSDF"]
    for key in ("Base Color", "Emission Color"):
        pb.inputs[key].keyframe_insert("default_value", frame=f)
    for key in ("Base Color", "Emission Color"):
        pb.inputs[key].default_value = (*color, 1)
        pb.inputs[key].keyframe_insert("default_value", frame=f + frames)


def pin(loc, height, color, name, radius=0.35, glow=4.0):
    """위치 표시 기둥 + 머리 (장소 설명용) — glow가 크면 흰색으로 날아가 색 구분이 안 됨"""
    m_ = emit_mat(name + "Mat", color, glow)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=radius * 0.25, depth=height,
                                        location=(loc.x, loc.y, 0.25 + height / 2))
    s = bpy.context.object
    s.data.materials.append(m_)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(loc.x, loc.y, 0.25 + height))
    h = bpy.context.object
    h.data.materials.append(m_)
    bpy.ops.object.shade_smooth()
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = (loc.x, loc.y, 0)
    for o in (s, h):
        o.parent = root
        bpy.context.view_layer.update()  # 부모 위치를 먼저 반영해야 자식이 두 배 거리로 밀리지 않음
        o.matrix_parent_inverse = root.matrix_world.inverted()
    return root, m_


def pop_in(obj, f, frames=6, scale=1.0):
    obj.scale = (0.001, 0.001, 0.001)
    obj.keyframe_insert("scale", frame=max(0, f - 1))
    obj.scale = (scale * 1.2,) * 3
    obj.keyframe_insert("scale", frame=f + frames // 2)
    obj.scale = (scale,) * 3
    obj.keyframe_insert("scale", frame=f + frames)


def _tree(obj):
    out = [obj]
    for c in obj.children:
        out += _tree(c)
    return out


def hide_until(obj, f):
    """f 프레임부터 보임 (자식까지 함께)"""
    for o in _tree(obj):
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=max(0, f - 1))
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=f)


def hide_from(obj, f):
    """f 프레임부터 안 보임 (자식까지 함께)"""
    for o in _tree(obj):
        o.keyframe_insert("hide_render", frame=f - 1)
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=f)


def satellite(loc, name="Satellite"):
    """감시 위성 — 몸통 + 태양전지판 두 장"""
    body = lib.mat("SatBody", (0.75, 0.68, 0.4), rough=0.3, metal=0.9)
    panel = lib.mat("SatPanel", (0.05, 0.1, 0.3), rough=0.25, metal=0.5)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.6, depth=1.6, location=loc)
    b = bpy.context.object
    b.data.materials.append(body)
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc
    b.parent = root
    bpy.context.view_layer.update()  # 부모 위치를 먼저 반영해야 자식이 두 배 거리로 밀리지 않음
    b.matrix_parent_inverse = root.matrix_world.inverted()
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(loc[0] + sx * 2.0, loc[1], loc[2]))
        p = bpy.context.object
        p.scale = (2.6, 1.0, 0.06)
        p.data.materials.append(panel)
        p.parent = root
        bpy.context.view_layer.update()  # 부모 위치를 먼저 반영해야 자식이 두 배 거리로 밀리지 않음
        p.matrix_parent_inverse = root.matrix_world.inverted()
    return root


def ray(p0, p1, name, mat_, width=0.08):
    """빛줄기 (원인→결과: 해 → 구름 → 위성)"""
    return arc(p0, p1, 0.0, name, mat_, width=width, points=2)


def cloud_sheet(center, size, name="Cloud"):
    """높은 얼음 구름 — 하얀 반투명 판 여러 장 (햇빛을 되비추는 '거울' 역할)"""
    m_ = bpy.data.materials.new("CloudMat")
    m_.use_nodes = True
    pb = m_.node_tree.nodes["Principled BSDF"]
    pb.inputs["Base Color"].default_value = (0.95, 0.97, 1.0, 1)
    pb.inputs["Roughness"].default_value = 0.15
    pb.inputs["Alpha"].default_value = 0.75
    pb.inputs["Emission Color"].default_value = (0.9, 0.95, 1.0, 1)
    pb.inputs["Emission Strength"].default_value = 0.3
    out = []
    import random
    rnd = random.Random(4)
    for i in range(7):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1,
                                             location=(center[0] + rnd.uniform(-size, size) * 0.6,
                                                       center[1] + rnd.uniform(-size, size) * 0.6, center[2]))
        o = bpy.context.object
        o.scale = (size * rnd.uniform(0.35, 0.55), size * rnd.uniform(0.35, 0.55), 0.18)
        o.data.materials.append(m_)
        bpy.ops.object.shade_smooth()
        out.append(o)
    return out, m_
