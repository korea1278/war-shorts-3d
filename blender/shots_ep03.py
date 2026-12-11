"""3편 페트로프 — 하나의 3D 세계지도 위에서 이어지는 한 장면(ep03_world).

설명 원칙 (2026-12-11 사용자 지시서):
- 장식 금지. 모든 물체·움직임 = ①수치 비교 ②위치·경로·방향 ③원인→결과 중 하나
- 한 순간에 핵심 정보 하나: 지금 말하는 대상만 밝게(발광 ↑), 나머지는 어둡게
- 모든 키프레임은 대사 단어의 실제 발화 프레임(cues.json)에 맞춤
- 장면 전환 대신 같은 지도 위에서 카메라가 이어서 이동 (공간 연결성)
"""
import json
import math
import os

import bpy
from mathutils import Vector

import lib
import lib_map as M

ND = (-101.0, 47.5)        # 노스다코타 미니트맨 기지 일대 (경보가 가리킨 발사 지점)
MOSCOW = (37.6, 55.75)
SERP = (37.4, 54.9)        # 세르푸호프-15 벙커 (모스크바 남쪽 약 70km)
RADAR = (58.0, 58.0)       # 소련 지상 레이더 (설명용 대표 위치)


class Cues:
    """대사 → 프레임. cues.json(실제 발화)이 없으면 글자 수로 어림 (세션 시험용)"""

    def __init__(self, cues, script):
        self.lines = []
        if cues:
            self.lines = cues["lines"]
        else:
            t = 0.2
            for l in script["lines"]:
                d = len(l["say"]) / 6.3
                words, c = [], t
                for w in l["say"].split():
                    words.append([w, round(c * 30) + 1])
                    c += (len(w) + 1) / 6.3
                self.lines.append({"f0": round(t * 30) + 1, "f1": round((t + d) * 30) + 1, "words": words})
                t += d + 0.3

    def start(self, i):
        return self.lines[i]["f0"]

    def end(self, i):
        return self.lines[i]["f1"]

    def word(self, i, key):
        """i번째 문장에서 key로 시작하는 낱말의 발화 시작 프레임"""
        for w, f in self.lines[i]["words"]:
            if w.startswith(key) or key in w:
                return f
        return self.start(i)


def _cam_station(cam, aim, f, loc, target, hold=None, lens=None):
    """f 프레임까지 그 자리로 부드럽게 이동 (이전 자리에서 이어짐)"""
    cam.location = loc
    cam.keyframe_insert("location", frame=f)
    aim.location = target
    aim.keyframe_insert("location", frame=f)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)
    if hold:
        cam.keyframe_insert("location", frame=hold)
        aim.keyframe_insert("location", frame=hold)


def ep03_world(frames=1500, cues=None):
    sc_path = os.path.join(lib.ROOT, "episodes", "ep03-petrov", "script.json")
    script = json.load(open(sc_path, encoding="utf-8"))
    C = Cues(cues, script)
    M.set_rotation(ND, MOSCOW)            # 미국 → 모스크바가 화면 위쪽으로
    lib.world((0.01, 0.012, 0.02), 1.0)
    M.build_map()
    nd, mo, sp, rd = M.proj(*ND, 0.3), M.proj(*MOSCOW, 0.3), M.proj(*SERP, 0.3), M.proj(*RADAR, 0.3)
    ussr_m, usa_m = bpy.data.materials["MapUSSR"], bpy.data.materials["MapUSA"]

    # ---- 조명: 경보(붉음) → 분석(차가운 파랑) → 원인(햇빛) → 결말(따뜻함) ----
    key = lib.sun(rot=(math.radians(40), 0, math.radians(15)), energy=2.5, color=(0.8, 0.85, 1.0), angle=8)
    alarm = lib.area((mo.x, mo.y, 18), (0, 0, 0), energy=0, size=26, color=(1.0, 0.12, 0.08))
    for f, e in [(1, 0), (C.word(0, "경보"), 0), (C.word(0, "경보") + 4, 5000), (C.end(5), 5000), (C.start(6) + 10, 0)]:
        alarm.data.energy = e
        alarm.data.keyframe_insert("energy", frame=f)
    for f, (e, col) in [(1, (2.5, (0.8, 0.85, 1.0))), (C.start(6), (2.5, (0.8, 0.85, 1.0))),
                        (C.start(11), (2.5, (0.8, 0.85, 1.0))), (C.start(11) + 15, (4.0, (1.0, 0.85, 0.6))),
                        (C.start(13), (4.0, (1.0, 0.85, 0.6))), (C.start(13) + 20, (3.5, (1.0, 0.8, 0.55)))]:
        key.data.energy = e
        key.data.color = col
        key.data.keyframe_insert("energy", frame=f)
        key.data.keyframe_insert("color", frame=f)

    # ---- ① 위치: 소련은 경보 순간 붉게 빛남 (경보가 울린 나라) ----
    p = ussr_m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (1.0, 0.1, 0.05, 1)
    for f, s in [(1, 0.0), (C.word(0, "경보"), 0.0), (C.word(0, "경보") + 4, 0.6), (C.end(5), 0.6), (C.start(6) + 10, 0.2)]:
        p.inputs["Emission Strength"].default_value = s
        p.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)

    # ---- ② 경로: 미사일 5발 (노스다코타 → 모스크바, 북극 넘어) ----
    red = M.emit_mat("Missile", (1.0, 0.12, 0.06), 3.5)
    starts = [nd + Vector((dx, dy, 0)) for dx, dy in [(0, 0), (0.9, 0.4), (-0.8, 0.5), (0.5, -0.7), (-0.4, -0.9)]]
    missiles = []
    f1 = C.word(1, "한")
    draw = 40
    missiles.append(M.arc(starts[0], mo, 12.0, "Missile1", red, width=0.14))
    M.draw_on(missiles[0], f1, f1 + draw)
    f5 = C.word(2, "다섯")
    span = max(12, C.end(2) - f5)
    for k in range(1, 5):
        a = M.arc(starts[k], mo + Vector((0.15 * k, -0.1 * k, 0)), 12.0 - 0.6 * k, f"Missile{k + 1}", red, width=0.14)
        fk = f5 + int((k - 1) * span / 4)
        M.draw_on(a, fk, fk + max(10, min(draw, C.end(2) - 6 - fk)))  # 5발째까지 문장 안에 다 그려짐
        missiles.append(a)
    # 발사 지점 표시 (미국 쪽)
    nd_pin, nd_pm = M.pin(nd, 1.6, (0.25, 0.55, 1.0), "PinND", radius=0.4, glow=1.5)

    # ---- ① 인물·장소: 세르푸호프-15 벙커와 페트로프 ----
    sp_pin, sp_pm = M.pin(sp + Vector((0, 0.3, 0)), 3.2, (1.0, 0.78, 0.15), "PinSerp", radius=0.2, glow=1.5)
    M.pop_in(sp_pin, C.word(3, "페트로프"))
    mo_pin, mo_pm = M.pin(mo - Vector((0, 0.3, 0)), 2.2, (1.0, 0.2, 0.15), "PinMoscow", radius=0.24, glow=1.5)

    # ---- ③ 원인→결과: 보고 → 반격 ----
    rep_m = M.emit_mat("Report", (1.0, 0.3, 0.1), 4.0)
    report = M.arc(Vector((sp.x, sp.y + 0.3, 3.7)), Vector((mo.x, mo.y - 0.3, 2.7)), 1.2, "Report", rep_m, width=0.06)
    M.draw_on(report, C.word(4, "보고"), C.word(4, "보고") + 18)
    import random
    rnd = random.Random(3)
    counter = []
    cm = M.emit_mat("Counter", (1.0, 0.35, 0.1), 2.0)
    for i in range(40):
        a0 = M.proj(rnd.uniform(40, 100), rnd.uniform(50, 62), 0.3)
        a1 = M.proj(rnd.uniform(-120, -78), rnd.uniform(32, 48), 0.3)
        counter.append((a0, a1))
    cbund = M.arcs_bundle(counter, 0.22, "CounterStrike", cm, width=0.06)
    fr = C.word(5, "반격")
    M.draw_on(cbund, fr, fr + 30)
    M.hide_from(cbund, C.start(6) + 8)  # '그런데' — 아직 일어나지 않은 일이므로 걷어 냄

    # ---- ① 크기 비교: 진짜 선제공격(수백 발) vs 경보(5발) ----
    ghost_m = M.emit_mat("Ghost", (0.8, 0.88, 1.0), 0.7)
    pairs = []
    for i in range(300):
        a0 = M.proj(rnd.uniform(-118, -82), rnd.uniform(33, 49), 0.3)
        a1 = M.proj(rnd.uniform(30, 105), rnd.uniform(45, 66), 0.3)
        pairs.append((a0, a1))
    ghost = M.arcs_bundle(pairs, 0.2, "Ghost300", ghost_m, width=0.03)
    fg = C.word(7, "수백")
    M.draw_on(ghost, fg, fg + 24)
    f5b = C.word(7, "다섯")
    M.fade(ghost, ghost_m, f5b, 0.15)                 # 수백 발은 흐리게
    rm = red.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    rm.keyframe_insert("default_value", frame=f5b)    # 5발만 더 밝게 → 대비
    rm.default_value = 7.0
    rm.keyframe_insert("default_value", frame=f5b + 8)
    M.hide_from(ghost, C.start(8) + 6)

    # ---- ③ 확인 신호 없음: 지상 레이더가 훑어도 잡히는 것 없음(초록 유지) ----
    rad_m = M.emit_mat("Radar", (0.2, 1.0, 0.4), 4.0)
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=5.0, fill_type="NOTHING", location=(rd.x, rd.y, 0.4))
    ring = bpy.context.object
    ring.data.materials.append(rad_m)
    bpy.ops.object.convert(target="CURVE")
    ring.data.bevel_depth = 0.05
    bpy.ops.mesh.primitive_cube_add(size=1, location=(rd.x, rd.y, 0.45))
    beam = bpy.context.object
    beam.scale = (0.08, 5.0, 0.04)
    beam.data.materials.append(rad_m)
    bpy.ops.transform.translate(value=(0, 2.5, 0))
    beam_root = bpy.data.objects.new("RadarRoot", None)
    bpy.context.collection.objects.link(beam_root)
    beam_root.location = (rd.x, rd.y, 0.45)
    beam.parent = beam_root
    bpy.context.view_layer.update()  # 부모 위치를 먼저 반영해야 자식이 두 배 거리로 밀리지 않음
    beam.matrix_parent_inverse = beam_root.matrix_world.inverted()
    f8 = C.start(8)
    for o in (ring, beam):
        M.hide_until(o, f8)
        M.hide_from(o, C.start(9) + 10)
    beam_root.rotation_euler = (0, 0, 0)
    beam_root.keyframe_insert("rotation_euler", frame=f8)
    beam_root.rotation_euler = (0, 0, -math.pi * 4)  # 두 바퀴 훑기
    beam_root.keyframe_insert("rotation_euler", frame=C.end(8) + 6)

    # ---- ③ 판단: 보고 화살표가 초록(컴퓨터 오류)으로, 5발은 회색으로 ----
    f9 = C.word(9, "오류")
    M.recolor(rep_m, f9, (0.2, 1.0, 0.4))
    M.recolor(red, f9, (0.35, 0.35, 0.38))
    rm.keyframe_insert("default_value", frame=f9)
    rm.default_value = 2.0
    rm.keyframe_insert("default_value", frame=f9 + 8)
    # ---- ② 결과: 예상 도착 시각이 지나도 오지 않음 → 궤적이 거두어짐, 모스크바 초록 ----
    f10 = C.word(10, "지나도")
    for a in missiles:
        cu = a.data
        cu.keyframe_insert("bevel_factor_start", frame=f10)
        cu.bevel_factor_start = 1.0
        cu.keyframe_insert("bevel_factor_start", frame=f10 + 30)
    M.recolor(mo_pm, C.word(10, "오지"), (0.2, 1.0, 0.45))

    # ---- ③ 원인: 해 → 높은 구름 → 위성 (반사된 햇빛을 미사일 불꽃으로 착각) ----
    cloud_c = Vector((nd.x, nd.y, 3.0))
    clouds, cmat = M.cloud_sheet(cloud_c, 4.0)
    for o in clouds:
        M.hide_until(o, C.start(11))
    sun_pos = cloud_c + Vector((-4.5, 2, 18))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.6, location=sun_pos)
    sun_o = bpy.context.object
    sun_o.data.materials.append(M.emit_mat("SunBall", (1.0, 0.8, 0.4), 30))
    M.hide_until(sun_o, C.start(11))
    sat_pos = cloud_c + Vector((4.5, 2, 15))
    sat = M.satellite(tuple(sat_pos))
    M.hide_until(sat, C.start(11))
    sun_m = M.emit_mat("SunRay", (1.0, 0.85, 0.45), 10)
    r1 = M.ray(sun_pos, cloud_c + Vector((0, 0, 0.2)), "RaySunCloud", sun_m, width=0.12)
    M.draw_on(r1, C.word(11, "햇빛") - 6, C.word(11, "햇빛") + 14)
    r2 = M.ray(cloud_c + Vector((0, 0, 0.2)), sat_pos, "RayCloudSat", sun_m, width=0.12)
    M.draw_on(r2, C.word(12, "위성"), C.word(12, "위성") + 16)
    flash_m = M.emit_mat("Glint", (1.0, 0.6, 0.25), 25)
    ff = C.word(12, "불꽃")
    glints = []
    for k, s0 in enumerate(starts):  # 구름 위 반짝임 5개 = 위성이 본 '발사 불꽃' 5개
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=(s0.x, s0.y, 3.3))
        g = bpy.context.object
        g.data.materials.append(flash_m)
        M.pop_in(g, ff + k * 3)
        glints.append(g)
    for o in clouds + [sun_o, sat, r1, r2] + glints:
        M.hide_from(o, C.start(13))

    # ---- 결말: 한 사람의 판단 — 페트로프 기둥만 밝게 ----
    fp = C.word(13, "한")
    sp_e = sp_pm.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    sp_e.keyframe_insert("default_value", frame=fp)
    sp_e.default_value = 18
    sp_e.keyframe_insert("default_value", frame=fp + 10)
    sp_pin.keyframe_insert("scale", frame=fp)
    sp_pin.scale = (1.6, 1.6, 1.6)
    sp_pin.keyframe_insert("scale", frame=fp + 10)

    # ---- 카메라: 같은 지도 위에서 이어서 이동 (대사 시작 + 0.5초 안에 도착) ----
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=30)
    aim = bpy.data.objects.new("CamAim", None)
    bpy.context.collection.objects.link(aim)
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    mid = (nd + mo) / 2

    def look(t, d, pitch, yaw=32):
        """t를 남서쪽에서 pitch도로 내려다봄. 모든 자리에서 같은 방향(yaw)이라 화면 속 방위가 바뀌지 않음.
        yaw가 0이면 미국→모스크바 궤적이 시선과 같은 평면이라 곡선이 일직선으로 보임 → 비스듬히"""
        pr, yr = math.radians(pitch), math.radians(yaw)
        h = d * math.cos(pr)
        cam_p = t + Vector((-h * math.sin(yr), -h * math.cos(yr), d * math.sin(pr)))
        # 화면 아래쪽 자막(세로 29~42%)을 피하도록 핵심을 화면 위 60% 높이에 둠: 시선을 대상보다 조금 앞(아래)으로
        fwd = (t - cam_p).normalized()
        return (cam_p, t + fwd * 0 - Vector((0, 0, d * 0.16)))

    T = 15  # 이동 프레임
    side = (cloud_c + Vector((-12, -27, 9)), cloud_c + Vector((0, 2, 9)))
    st = [
        (1, *look(mid, 56, 56), 30),                                   # 0 전체: 미국·소련·경보
        (C.start(1) + 3, *look(mid + Vector((0, -9, 3)), 46, 54), 30),   # 1 발사 지점과 첫 궤적
        (C.start(2) + 3, *look(mid + Vector((0, -7, 3)), 50, 54), 30),  # 2 경로 전체 5발
        (C.start(3) + 3, *look(sp + Vector((0, 0.1, 2.0)), 9, 30, yaw=90), 32),  # 3 벙커
        (C.start(4) + 3, *look((sp + mo) / 2 + Vector((0, 0, 2.8)), 10, 28, yaw=90), 32),  # 4 보고
        (C.start(5) + 3, *look(mid, 56, 56), 30),                      # 5 반격
        (C.start(6) + 3, *look(mid + Vector((0, -1, 2)), 54, 58), 30),
        (C.start(7) + 3, *look(mid + Vector((0, 0, 3)), 58, 58), 28),                      # 7 수백 vs 5
        (C.start(8) + 3, *look(rd, 20, 62), 30),                       # 8 레이더
        (C.start(9) + 3, *look(mid + Vector((0, 3, 3)), 50, 56), 30),  # 9 판단
        (C.start(10) + 3, *look(mo + Vector((0, -2, 1)), 40, 86), 30),  # 10 도착 0
        (C.start(11) + 3, *side, 28),                                  # 11 원인: 해·구름·위성
        (C.start(12) + 3, side[0] + Vector((0.5, 4, 1)), side[1] + Vector((0.5, 0, 1)), 28),  # 12 착각
        (C.start(13) + 3, *look(mid + Vector((0, 2, 0)), 56, 64), 30),  # 13 결말
        (frames, *look(mid + Vector((0, 2, 0)), 64, 66), 30),
    ]
    prev = None
    for k, (f, loc, tgt, lens) in enumerate(st):
        if prev is not None:  # 앞 자리에서 앞 문장이 끝날 때까지 머물렀다가 이동 (뚝 끊김 없음)
            hold_f = max(prev[0] + 1, f - T)
            if 1 <= k <= 14:
                hold_f = max(prev[0] + 1, min(hold_f, C.end(k - 1)), f - 2 * T)  # 이동은 대사 시작 직전에 끝남 (핵심 정보가 뜨기 전에 도착)
            _cam_station(cam, aim, hold_f, prev[1], prev[2], lens=prev[3])
        _cam_station(cam, aim, f, loc, tgt, lens=lens)
        prev = (f, loc, tgt, lens)
    # 보기 점검용 (blender/check_view.py): (프레임, 화면에 보여야 할 물체)
    bpy.context.scene["checks"] = json.dumps([
        [f1 + draw, ["Missile1", "PinND"]], [C.end(2) - 2, ["Missile5", "PinMoscow"]],
        [C.word(3, "페트로프") + 8, ["PinSerp"]], [C.word(4, "보고") + 18, ["Report"]],
        [fr + 30, ["CounterStrike"]], [f5b + 8, ["Ghost300", "Missile1"]], [C.end(8), ["RadarRoot"]],
        [f9 + 8, ["Report"]], [C.word(11, "햇빛") + 14, ["RaySunCloud"]], [C.word(12, "위성") + 16, ["Satellite", "RayCloudSat"]],
        [fp + 10, ["PinSerp"]]])
    return 1, frames


SHOTS3 = {"ep03_world": ep03_world}
