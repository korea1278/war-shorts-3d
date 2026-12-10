"""2편 메러디스 빅토리호 — 3D 장면. 배는 늘 뱃머리(앞모습)가 카메라 쪽을 향한다 (+Y로 진행, 카메라는 +Y 쪽)."""
import math

import bpy

import lib


def _night_sea(frames, fog=0.006, wave=1.0, snow=True, snow_center=(0, 80, 0)):
    lib.world((0.02, 0.03, 0.05), 1.0)
    lib.fog_box(size=(500, 500, 90), center=(0, 40, 35), density=fog, color=(0.6, 0.66, 0.76))
    lib.sun(rot=(math.radians(62), 0, math.radians(20)), energy=0.7, color=(0.6, 0.7, 1.0), angle=5)
    lib.ocean(size=600, wave=wave, frames=frames)
    if snow:
        lib.snow(center=snow_center, size=(50, 50, 30), frames=frames)
    bpy.context.scene.view_settings.exposure = 0.4


def _cam(loc0, loc1, target, frames, lens=30, shake=0.0):
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=lens, shake=shake)
    aim = bpy.data.objects.new("AimS", None)
    bpy.context.collection.objects.link(aim)
    aim.location = target
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    for f, p in ((1, loc0), (frames, loc1)):
        cam.location = p
        cam.keyframe_insert("location", frame=f)
    return cam, aim


def _sail(ship, y0, y1, frames):
    for f, y in ((1, y0), (frames, y1)):
        ship.location = (ship.location[0], y, ship.location[2])
        ship.keyframe_insert("location", frame=f)
    for fc in ship.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# 1) 훅 — 눈 내리는 밤바다, 피란민이 빽빽한 배가 카메라 쪽으로
def s2_hook(frames=120):
    _night_sea(frames)
    ship, deck = lib.victory_ship(crowd=4500)
    _sail(ship, 0, 14, frames)
    _cam((9, 120, 5), (7, 118, 8), (0, 60, 8), frames, lens=30, shake=0.01)
    return 1, frames


def _pier(frames, crowd=7000):
    lib.world((0.02, 0.025, 0.04), 1.0)
    lib.fog_box(size=(300, 300, 60), center=(0, 0, 25), density=0.01, color=(0.62, 0.62, 0.7))
    lib.sun(rot=(math.radians(62), 0, math.radians(40)), energy=0.6, color=(0.6, 0.7, 1.0), angle=5)
    lib.ocean(size=400, wave=0.6, frames=frames)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.8))
    pier = bpy.context.object
    pier.scale = (40, 140, 3)
    pier.data.materials.append(lib.mat("Concrete", (0.2, 0.2, 0.21), rough=0.9))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 2.32))
    top = bpy.context.object
    top.scale = (38, 136, 1)
    top.data.materials.append(lib.mat("PierTop", (0.6, 0.6, 0.62), rough=0.95))  # 눈 덮인 부두
    lib.crowd_on(top, crowd, seed=5)
    import random
    rnd = random.Random(7)
    for i in range(7):  # 모닥불·드럼통 불
        x, y = rnd.uniform(-16, 16), rnd.uniform(-60, 60)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=0.9, location=(x, y, 2.8))
        bpy.context.object.data.materials.append(lib.mat("Drum", (0.1, 0.08, 0.06), rough=0.7))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.45, location=(x, y, 3.4))
        bpy.context.object.data.materials.append(lib.mat("Fire", (1, 0.4, 0.1), emit=(1.0, 0.45, 0.12), emit_strength=15))
        bpy.ops.object.light_add(type="POINT", location=(x, y, 4))
        l_ = bpy.context.object
        l_.data.energy = 1800
        l_.data.color = (1.0, 0.5, 0.2)
        for f, e in ((1, 1800), (7, 1400), (13, 2000), (19, 1500), (25, 1900)):
            l_.data.energy = e
            l_.data.keyframe_insert("energy", frame=f)
        for fc in l_.data.animation_data.action.fcurves:
            fc.modifiers.new("CYCLES")
    lib.snow(center=(0, 40, 2), size=(50, 50, 30), frames=frames)
    return top


# 2) 흥남 부두 — 눈 덮인 부두를 가득 메운 피란민, 드럼통 불, 멀리 포성
def s2_harbor(frames=150):
    _pier(frames)
    ship, _ = lib.victory_ship(loc=(48, 10, 0), crowd=0, lit=True)
    lib.flashes([(-80, -120, 30), (60, -160, 40)], [20, 85], energy=400000, dur=6)
    _cam((10, 62, 9), (7, 52, 12), (-2, 10, 2), frames, lens=28)
    bpy.context.scene.view_settings.exposure = 0.5
    return 1, frames


# 3) 화물선 도착 — 부두 쪽으로 다가오는 뱃머리, 탐조등
def s2_arrive(frames=100):
    _pier(frames, crowd=4000)
    ship, _ = lib.victory_ship(loc=(46, -40, 0), lit=True)
    _sail(ship, -40, -20, frames)
    lib.searchlight((46, 52, 18), (10, 60, 2), energy=150000)
    _cam((18, 70, 4.5), (17, 67, 5), (44, 30, 8), frames, lens=26)
    bpy.context.scene.view_settings.exposure = 0.5
    return 1, frames


# 4) 선교 — 불 켜진 조타실 창문, 그 안의 선장 실루엣
def s2_bridge(frames=110):
    _night_sea(frames, fog=0.004, snow_center=(0, -2, 6))
    ship, _ = lib.victory_ship(lit=True, crowd=1500)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=1.2, location=(0.6, -1.4, 13.6))
    cap = bpy.context.object
    cap.data.materials.append(lib.mat("Captain", (0.02, 0.02, 0.025), rough=0.9))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.18, location=(0.6, -1.4, 14.4))
    bpy.context.object.data.materials.append(lib.mat("CaptainHead", (0.02, 0.02, 0.025), rough=0.9))
    _cam((7, 24, 15.5), (4, 13, 15), (0.5, 0, 14), frames, lens=40)
    return 1, frames


# 5) 화물칸 — 열린 해치 아래 빽빽한 사람들, 위에서 내려오는 짐판
def s2_hold(frames=120):
    lib.world((0.01, 0.012, 0.02), 1.0)
    steel = lib.mat("HoldSteel", (0.12, 0.12, 0.12), rough=0.6, metal=0.5)
    for (x, y, z, sx, sy, sz) in [(0, 0, 0, 24, 16, 0.4), (-12, 0, 6, 0.4, 16, 12), (12, 0, 6, 0.4, 16, 12),
                                  (0, -8, 6, 24, 0.4, 12), (0, 8, 6, 24, 0.4, 12)]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
        o = bpy.context.object
        o.scale = (sx, sy, sz)
        o.data.materials.append(steel)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.21))
    fl = bpy.context.object
    fl.scale = (23, 15, 1)
    lib.crowd_on(fl, 1300, seed=9)
    # 해치 밖 하늘빛 + 갑판 작업등
    lib.area((0, 0, 14), (0, 0, 0), energy=900, size=8, color=(0.75, 0.8, 1.0))
    lib.area((-6, -4, 10), (math.radians(20), 0, 0), energy=900, size=4, color=(1.0, 0.75, 0.45))
    lib.fog_box(size=(30, 30, 20), center=(0, 0, 8), density=0.02, color=(0.8, 0.82, 0.9))
    lib.snow(center=(0, 0, 6), size=(10, 8, 12), n=600, frames=frames, speed=0.8)
    # 크레인으로 내려오는 짐판 + 사람 12명
    bpy.ops.mesh.primitive_cube_add(size=1, location=(2, 1, 16))
    pal = bpy.context.object
    pal.scale = (3, 3, 0.2)
    pal.data.materials.append(lib.mat("Pallet", (0.3, 0.22, 0.14), rough=0.8))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(2, 1, 16.11))
    pt = bpy.context.object
    pt.scale = (2.8, 2.8, 1)
    pt.data.materials.append(bpy.data.materials["Pallet"])
    ps_ = lib.crowd_on(pt, 12, seed=3)
    ps_.settings.particle_size = 1.35 / 2.8  # 짐판 크기만큼 커지지 않게
    pt.parent = pal
    pt.matrix_parent_inverse = pal.matrix_world.inverted()
    for f, z in ((1, 16), (frames, 4.5)):
        pal.location = (2, 1, z)
        pal.keyframe_insert("location", frame=f)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=30, location=(2, 1, 31))
    cab = bpy.context.object
    cab.data.materials.append(steel)
    cab.parent = pal
    cab.matrix_parent_inverse = pal.matrix_world.inverted()
    _cam((-1, -3, 19), (-1, -2.5, 15), (1, 0.5, 0), frames, lens=24)
    bpy.context.scene.view_settings.exposure = 0.0
    return 1, frames


# 6) 출항 — 항구 불빛을 뒤로하고 카메라 쪽으로 나아가는 배
def s2_depart(frames=100):
    _night_sea(frames, fog=0.005)
    ship, _ = lib.victory_ship(crowd=4500)
    _sail(ship, -10, 6, frames)
    for i in range(14):  # 멀리 항구 불빛
        bpy.ops.object.light_add(type="POINT", location=(-120 + i * 18, -260, 6))
        bpy.context.object.data.energy = 40000
        bpy.context.object.data.color = (1.0, 0.6, 0.3)
    _cam((-10, 112, 2.5), (-8, 108, 3.5), (0, 55, 8), frames, lens=28)
    return 1, frames


# 7) 기뢰 — 안개 낀 바다 위 떠 있는 기뢰, 그 뒤로 다가오는 뱃머리
def s2_mines(frames=90):
    _night_sea(frames, fog=0.012, wave=0.8, snow=False)
    ship, _ = lib.victory_ship(crowd=2500)
    _sail(ship, -40, -26, frames)
    lib.sea_mine((3.5, 52, 0.4), 1.4)
    lib.sea_mine((-9, 30, 0.3), 1.4)
    lib.sea_mine((12, 20, 0.3), 1.4)
    bpy.ops.object.light_add(type="AREA", location=(6, 62, 6))
    a = bpy.context.object
    a.data.energy = 600
    a.data.size = 4
    a.rotation_euler = (math.radians(60), 0, math.radians(200))
    _cam((5, 66, 1.6), (4.5, 64, 1.8), (0, 40, 4), frames, lens=30, shake=0.01)
    return 1, frames


# 8) 아기 — 화물칸 구석 등불 아래 포대기에 싸인 아기
def s2_baby(frames=150):
    lib.world((0.008, 0.008, 0.01), 1.0)
    steel = lib.mat("HoldSteel", (0.12, 0.12, 0.12), rough=0.6, metal=0.5)
    bpy.ops.mesh.primitive_plane_add(size=20)
    bpy.context.object.data.materials.append(steel)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.5, 2))
    w = bpy.context.object
    w.scale = (10, 0.3, 4)
    w.data.materials.append(steel)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.05))
    bl = bpy.context.object
    bl.scale = (1.6, 1.2, 1)
    bl.data.materials.append(lib.mat("Blanket2", (0.35, 0.12, 0.08), rough=0.95))
    b = lib.bundle((0, 0, 0.18))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 2.0, 0.02))
    rp = bpy.context.object
    rp.scale = (6, 0.8, 1)
    rp.data.materials.append(steel)
    lib.crowd_on(rp, 8, seed=11)  # 뒤쪽 벽 앞에 앉은 사람 몇 명 (흐릿하게)
    lib.lantern((0.7, 0.4, 1.1), energy=90)
    lib.fog_box(size=(12, 12, 6), center=(0, 0, 2), density=0.05, color=(1.0, 0.85, 0.65))
    cam, aim = _cam((0.7, -2.6, 1.3), (0.5, -2.1, 1.1), (0, 0.1, 0.2), frames, lens=40)
    lib.dof(cam, b, fstop=2.2)
    bpy.context.scene.view_settings.exposure = 0.5
    return 1, frames


# 9) 거제도 — 성탄절 아침 햇살, 섬 앞에 닿는 배
def s2_dawn(frames=150):
    lib.world((0.55, 0.45, 0.4), 0.8)
    lib.fog_box(size=(600, 600, 90), center=(0, 0, 35), density=0.004, color=(1.0, 0.82, 0.65))
    lib.sun(rot=(math.radians(80), 0, 0), energy=4.0, color=(1.0, 0.78, 0.55), angle=1.5)
    lib.ocean(size=700, wave=0.5, frames=frames, color=(0.02, 0.04, 0.06))
    g = lib.ground(size=500, noise=14, color=(0.12, 0.13, 0.08), detail=120)
    g.location = (0, -330, -6)
    ship, _ = lib.victory_ship(crowd=4500, lit=False)
    _sail(ship, -8, 8, frames)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=14, location=(30, -420, 30))
    sd = bpy.context.object
    sd.data.materials.append(lib.mat("SunDisk2", (1, 0.8, 0.5), emit=(1.0, 0.78, 0.5), emit_strength=20))
    _cam((-22, 120, 6), (-18, 116, 10), (0, 50, 10), frames, lens=30)
    return 1, frames


# 10) 기네스 — 아침 바다를 카메라 쪽으로 나아가는 뱃머리, 카메라가 천천히 올라감
def s2_legend(frames=200):
    lib.world((0.5, 0.42, 0.38), 0.8)
    lib.fog_box(size=(600, 600, 90), center=(0, 0, 35), density=0.004, color=(1.0, 0.85, 0.7))
    lib.sun(rot=(math.radians(72), 0, math.radians(20)), energy=4.0, color=(1.0, 0.82, 0.6), angle=1.5)
    lib.ocean(size=700, wave=0.6, frames=frames, color=(0.02, 0.04, 0.06))
    ship, _ = lib.victory_ship(crowd=4500, lit=False)
    _sail(ship, -6, 10, frames)
    _cam((10, 110, 2.5), (8, 112, 26), (0, 50, 9), frames, lens=26)
    return 1, frames


SHOTS2 = {f.__name__: f for f in [s2_hook, s2_harbor, s2_arrive, s2_bridge, s2_hold, s2_depart, s2_mines,
                                   s2_baby, s2_dawn, s2_legend]}


# 썸네일 배경 — 눈 내리는 밤, 피란민으로 가득 찬 뱃머리를 비스듬히 앞에서
def thumb2(frames=30):
    _night_sea(frames, fog=0.005, snow_center=(8, 95, 0))
    ship, deck = lib.victory_ship(crowd=6000)
    bpy.context.scene.view_settings.exposure = 0.7
    _cam((14, 104, 13), (14, 104, 13), (-1, 52, 6), frames, lens=30)
    return 1, frames


SHOTS2["thumb2"] = thumb2
