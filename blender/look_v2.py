"""화면 표준 v2 — 참고 영상(밝은 게임 톤 3D) 따라잡기.

render_shot.py --look 2 로 장면을 다 만든 뒤 한 번에 적용한다.
1) 모서리 둥글리기(베벨)·부드러운 면  2) 카메라에 붙은 키·필·림 조명
3) 바탕(하늘) 밝기 올림 · 안개 줄임  4) AgX Punchy(채도·대비) + 노출
"""
import bpy
import math


def _bevel(o):
    if o.type != "MESH" or o.data is None:
        return
    if o.get("nobevel") or o.name.startswith(("Gas", "Cloud")):
        return
    if any(m.type in ("SKIN", "ARMATURE", "OCEAN", "PARTICLE_SYSTEM", "BEVEL") for m in o.modifiers):
        return
    if len(o.data.polygons) > 4000 or len(o.data.polygons) < 4:
        return
    d = max(o.dimensions) if o.dimensions else 0
    if d < 0.02:
        return
    m = o.modifiers.new("LookBevel", "BEVEL")
    m.width = min(0.03, d * 0.04)
    m.segments = 2
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(35)
    m.harden_normals = True
    m.use_clamp_overlap = True
    for p in o.data.polygons:
        p.use_smooth = True


def _cam_light(cam, name, loc, energy, size, color):
    L = bpy.data.lights.new(name, "AREA")
    L.energy, L.size, L.color = energy, size, color
    ob = bpy.data.objects.new(name, L)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = cam
    ob.location = loc
    # 카메라 앞쪽(-Z) 피사체를 향하게
    import mathutils
    v = mathutils.Vector((0, 0, -6)) - mathutils.Vector(loc)
    ob.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    return ob


def _saturate(f=1.6, light=1.15):
    import colorsys
    for mt in bpy.data.materials:
        if not mt.use_nodes:
            continue
        for n in mt.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                c = n.inputs["Base Color"].default_value
                h, l, s_ = colorsys.rgb_to_hls(c[0], c[1], c[2])
                r, g, b = colorsys.hls_to_rgb(h, min(1, l * light), min(1, s_ * f))
                n.inputs["Base Color"].default_value = (r, g, b, 1)


def _sky(w, top=(0.12, 0.26, 0.62), horizon=(0.5, 0.62, 0.8), strength=0.8):
    """바탕을 위는 파랗고 아래는 옅은 하늘 그라데이션으로 (인물 따뜻한 색과 대비)."""
    nt = w.node_tree
    bg = nt.nodes.get("Background")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*horizon, 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], bg.inputs[0])
    bg.inputs[1].default_value = strength


def apply(sc, key=350, ambient=1.0, night=False):
    for o in list(bpy.data.objects):
        _bevel(o)
    _saturate(sc.get("sat", 1.6), sc.get("light", 1.15))
    w = sc.world
    if w and w.use_nodes:
        bg = w.node_tree.nodes.get("Background")
        if bg:
            if sc.get("night"):
                night = True
            if sc.get("own_sky"):
                pass
            elif night:
                _sky(w, (0.03, 0.06, 0.16), (0.10, 0.16, 0.30), 1.0)
            else:
                _sky(w)
    for o in bpy.data.objects:  # 안개는 절반으로
        for ms in (o.material_slots if o.type == "MESH" else []):
            mt = ms.material
            if mt and mt.use_nodes:
                for n in mt.node_tree.nodes:
                    if n.type == "PRINCIPLED_VOLUME":
                        n.inputs["Density"].default_value *= 0.4
    cam = sc.camera
    if cam and not sc.get("own_lights"):  # 컷마다 카메라가 바뀌는 장면은 자체 조명(own_lights)
        _cam_light(cam, "LookKey", (-2.2, 2.0, 0.5), key, 3.0, (1.0, 0.95, 0.88))
        _cam_light(cam, "LookFill", (2.5, -0.5, 0.5), key * 0.12, 4.0, (0.80, 0.88, 1.0))
        _cam_light(cam, "LookRim", (0.0, 3.5, -12.0), key * 1.6, 2.0, (0.85, 0.95, 1.0))
    try:
        sc.view_settings.look = sc.get("agx_look", "AgX - High Contrast")
    except Exception:
        pass
    sc.view_settings.exposure = sc.get("exposure", 0.0)
