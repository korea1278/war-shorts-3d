"""3D 장면 모음. 각 함수(frames)는 장면을 만들고 (1, frames)를 돌려준다.

원칙 (2026-12-09 사용자 지시): **모든 장면에서 말의 앞모습(얼굴)이 보이게** — 뒷모습 금지.
말은 늘 +Y 쪽으로 달리고, 카메라는 +Y 쪽(말 앞)에 둔다.
서 있는 자세가 없는 모델이라 서 있는 장면은 문·모래주머니로 다리를 가리고 상반신 위주로 잡는다.
"""
import math

import bpy

import lib


def _night_battle(g, fog=0.035):
    lib.world((0.03, 0.04, 0.06), 1.0)
    lib.fog_box(size=(120, 140, 50), center=(0, 20, 18), density=fog, color=(0.6, 0.66, 0.78))
    # 달빛은 말 뒤(-Y)에서 비쳐 테두리를 밝히고, 앞쪽은 약한 채움빛
    lib.sun(rot=(math.radians(62), 0, 0), energy=1.6, color=(0.6, 0.7, 1.0), angle=4)
    lib.sun(rot=(math.radians(55), 0, math.radians(160)), energy=0.35, color=(0.7, 0.75, 0.9), angle=10)
    bpy.context.scene.view_settings.exposure = 0.35


def _gallop_toward(frames, g, y0=-10.0, y1=6.0, x=0.0, speed=1.0, packs=True):
    root, m = lib.horse(gallop=True, speed=speed)
    if packs:
        lib.ammo_packs(root, m)
    lib.move_along(root, [(x, y0), (x + 0.3, (y0 + y1) / 2), (x, y1)], 1, frames, g=g)
    return root, m


def _cam_keys(cam, keys):
    for f, p in keys:
        cam.location = p
        cam.keyframe_insert("location", frame=f)


# 1) 훅 — 포탄 섬광 속에서 카메라를 향해 달려오는 레클리스
def hook_charge(frames=100):
    g = lib.ground(size=140, noise=1.4, color=(0.07, 0.055, 0.04), detail=200)
    _night_battle(g)
    root, m = _gallop_toward(frames, g, y0=-9, y1=4, speed=1.1)
    lib.rocks(g, n=40, area=(-12, 12, -20, 20), avoid=lambda y: 0)
    lib.stakes(g, [(-3.6, y) for y in range(-24, 12, 3)])
    lib.flashes([(-12, -30, 8), (10, -36, 10), (-4, -44, 14), (14, -26, 8)], [3, 30, 58, 84], energy=90000)
    lib.flare((6, -14, 26), (5, -12, 14), 1, frames, energy=2500)
    lib.smoke((-9, -22, 3), radius=5, seed=4)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=30, shake=0.03)
    lib.aim_at(cam, root, (0, 0, 1.05))
    lib.follow_front(cam, root, g, 1, frames, ahead=4.2, side=0.9, height=0.45)
    return 1, frames


# 2) 서울 경마장 — 새벽 햇살 속 흰 울타리 옆을 달려오는 경주마
def racetrack(frames=110):
    g = lib.ground(size=160, noise=0.25, color=(0.3, 0.22, 0.14), detail=120)
    lib.world((0.35, 0.3, 0.25), 0.6)
    lib.fog_box(size=(140, 160, 40), center=(0, 20, 15), density=0.012, color=(1.0, 0.85, 0.7))
    lib.sun(rot=(math.radians(76), 0, math.radians(-120)), energy=4.5, color=(1.0, 0.78, 0.55), angle=2)
    lib.rails(-40, 40)
    root, m = _gallop_toward(frames, g, y0=-12, y1=8, x=-1.2, speed=1.15, packs=False)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=45, shake=0.01)
    lib.aim_at(cam, root, (0, 0, 1.0))
    lib.follow_front(cam, root, g, 1, frames, ahead=6.0, side=2.2, height=0.8)
    return 1, frames


def _stable(horse_y=0.0):
    lib.world((0.01, 0.008, 0.006), 1.0)
    floor = lib.ground(size=30, noise=0.05, color=(0.16, 0.12, 0.07), detail=40)
    lib.planks_wall(-4, 4, horse_y + 1.6, h=3.2)
    lib.stall_door(0, horse_y - 0.55)
    lib.fog_box(size=(10, 10, 4), center=(0, 0, 2), density=0.06, color=(1.0, 0.85, 0.65))
    lib.lantern((-1.4, horse_y - 0.9, 2.3), energy=140)
    lib.area((2.5, -3, 3), (math.radians(60), 0, math.radians(35)), energy=120, size=3, color=(0.6, 0.7, 1.0))
    root, m = lib.horse(gallop=False, pose_frame=13)
    root.location = (0, horse_y - 0.1, 0)
    for f, a in [(1, 0.0), (40, 0.025), (80, -0.01), (120, 0.02), (160, 0.0)]:
        root.rotation_euler = (-a, 0, math.pi)
        root.keyframe_insert("rotation_euler", frame=f)
    return floor, root, m


# 3) 마구간 — 문 너머로 얼굴을 내민 말, 카메라가 천천히 다가감
def stable(frames=150):
    floor, root, m = _stable()
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=40)
    lib.aim_at(cam, root, (0, 0, 1.1))
    _cam_keys(cam, [(1, (0.8, -4.6, 1.25)), (frames, (0.45, -3.4, 1.2))])
    return 1, frames


# 4) 목발 — 앞쪽에 기대 놓은 나무 목발, 뒤로 흐릿한 말 얼굴
def crutch(frames=90):
    floor, root, m = _stable()
    c = lib.crutch((-0.9, -1.2, 0.0), lean=-0.2)
    lib.lantern((-0.9, -1.9, 1.8), energy=60)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=55)
    lib.aim_at(cam, c, (0.45, 0.4, 0.95))
    lib.dof(cam, c, fstop=2.2)
    _cam_keys(cam, [(1, (-0.1, -3.8, 1.15)), (frames, (-0.25, -3.3, 1.1))])
    return 1, frames


# 5) 탄약을 실은 말 — 흐린 낮, 진지 앞에서 상반신 앞모습
def loaded(frames=90):
    g = lib.ground(size=100, noise=1.0, color=(0.1, 0.08, 0.055), detail=140)
    lib.world((0.25, 0.27, 0.3), 0.7)
    lib.fog_box(size=(100, 100, 40), center=(0, 20, 15), density=0.02, color=(0.8, 0.82, 0.85))
    lib.sun(rot=(math.radians(50), 0, math.radians(150)), energy=2.0, color=(0.95, 0.95, 1.0), angle=8)
    root, m = lib.horse(gallop=False, pose_frame=13)
    root.location = (0, 0, lib.ground_height(g, 0, 0))
    root.rotation_euler = (0, 0, math.pi + 0.35)
    packs = lib.ammo_packs(root, m)
    for i in range(2):
        for k in range(3):
            sh = lib.shell((0, 0, 0), scale=0.9)
            sh.parent = packs[i]
            sh.location = (0.0, -0.1 + 0.1 * k, 0.2)
    lib.rocks(g, n=30, area=(-10, 10, 2, 30))
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=38)
    lib.aim_at(cam, root, (0, -0.4, 1.15))
    z = lib.ground_height(g, 0, -4)
    _cam_keys(cam, [(1, (1.8, -3.8, z + 1.0)), (frames, (0.6, -3.6, z + 1.15))])
    return 1, frames


# 6) 베가스 전초 — 밤하늘 조명탄과 포성, 능선 위를 가로질러 오는 작은 말
def outpost_wide(frames=90):
    g = lib.ground(size=200, slope=0.22, noise=3.0, color=(0.06, 0.05, 0.04), detail=200)
    _night_battle(g, fog=0.02)
    root, m = _gallop_toward(frames, g, y0=8, y1=18, x=-2.0, speed=1.0)
    lib.flare((-8, 40, 40), (-7, 38, 24), 1, frames, energy=9000)
    lib.flare((12, 52, 46), (11, 50, 30), 1, frames, energy=7000)
    lib.flashes([(-18, 60, 18), (16, 70, 22), (2, 80, 26), (-10, 45, 14)], [6, 26, 48, 70], energy=150000)
    lib.smoke((-15, 50, 16), radius=8, seed=5)
    lib.smoke((14, 58, 18), radius=9, seed=6)
    lib.stakes(g, [(x, 22) for x in range(-14, 14, 3)])
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=24)
    lib.aim_at(cam, root, (0, 6, 3.0))
    z = lib.ground_height(g, 1, 30)
    _cam_keys(cam, [(1, (1.5, 30, z + 1.2)), (frames, (1.2, 28.5, z + 1.6))])
    return 1, frames


# 7) 비탈길 — 언덕 위에서 내려다보는 카메라 쪽으로 기어오르는 말
def climb_front(frames=110):
    g = lib.ground(size=140, slope=0.3, noise=1.6, color=(0.07, 0.055, 0.04), detail=220)
    _night_battle(g, fog=0.03)
    lib.flare((4, 6, 30), (3, 8, 20), 1, frames, energy=6000)
    root, m = _gallop_toward(frames, g, y0=-6, y1=6, speed=0.9)
    lib.rocks(g, n=60, area=(-14, 14, -20, 20), avoid=lambda y: 0)
    lib.stakes(g, [(-3.2, y) for y in range(-20, 16, 3)])
    lib.flashes([(-10, -24, 4), (9, -30, 6), (-3, -38, 8), (12, -18, 4)], [8, 36, 62, 92], energy=110000)
    lib.smoke((8, -16, 3), radius=5, seed=7)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=28, shake=0.02)
    lib.aim_at(cam, root, (0, 0, 1.0))
    lib.follow_front(cam, root, g, 1, frames, ahead=5.0, side=-0.8, height=1.6)
    return 1, frames


# 8) 비탈길 2 — 낮은 옆앞에서 카메라 바로 옆을 스쳐 지나감
def climb_front2(frames=60):
    g = lib.ground(size=140, slope=0.3, noise=1.6, color=(0.07, 0.055, 0.04), detail=220)
    _night_battle(g, fog=0.03)
    lib.flare((-6, 4, 26), (-5, 6, 16), 1, frames, energy=6000)
    root, m = _gallop_toward(frames, g, y0=-7, y1=2.5, x=0.4, speed=1.0)
    lib.rocks(g, n=50, area=(-12, 12, -18, 18), avoid=lambda y: 0.4)
    lib.flashes([(12, -26, 6), (-8, -32, 8)], [10, 40], energy=110000)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=22, shake=0.02)
    lib.aim_at(cam, root, (0, 0.3, 1.0))
    z = lib.ground_height(g, -2.2, 5)
    _cam_keys(cam, [(1, (-2.2, 5.0, z + 0.4)), (frames, (-2.0, 5.6, z + 0.5))])
    return 1, frames


# 9) 쌓여 가는 탄약 상자 — 상자가 하나씩 늘어나고 뒤에 레클리스
def shells(frames=150):
    g = lib.ground(size=100, noise=0.6, color=(0.08, 0.065, 0.045), detail=100)
    lib.world((0.03, 0.03, 0.04), 1.0)
    lib.fog_box(size=(60, 60, 20), center=(0, 10, 8), density=0.03, color=(0.7, 0.72, 0.8))
    lib.sun(rot=(math.radians(65), 0, math.radians(190)), energy=1.2, color=(0.8, 0.85, 1.0), angle=6)
    lib.lantern((2.2, -0.8, 1.6), energy=220)
    root, m = lib.horse(gallop=False, pose_frame=13)
    root.location = (0.6, 2.4, lib.ground_height(g, 0.6, 2.4))
    root.rotation_euler = (0, 0, math.pi - 0.15)
    lib.ammo_packs(root, m)
    k = 0
    for row in range(4):
        for col in range(4):
            x = -1.6 + col * 0.66 + (0.33 if row % 2 else 0)
            z = lib.ground_height(g, x, 0.2) + 0.14 + row * 0.27
            lib.crate_with_shells((x, 0.2 - row * 0.02, z), pop_frame=4 + k * 7)
            k += 1
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=30)
    aim = bpy.data.objects.new("AimC", None)
    bpy.context.collection.objects.link(aim)
    aim.location = (0.1, 1.0, 0.9)
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    z0 = lib.ground_height(g, 0, -4)
    _cam_keys(cam, [(1, (0.4, -4.2, z0 + 0.7)), (frames, (0.2, -4.6, z0 + 2.0))])
    return 1, frames


# 10) 폭발 — 바로 옆에서 포탄이 터져도 멈추지 않고 달려오는 말
def blast(frames=100):
    g = lib.ground(size=140, noise=1.4, color=(0.07, 0.055, 0.04), detail=200)
    _night_battle(g, fog=0.03)
    root, m = _gallop_toward(frames, g, y0=-9, y1=4, speed=1.15)
    lib.rocks(g, n=40, area=(-12, 12, -20, 16), avoid=lambda y: 0)
    lib.explosion((-3.2, -6.5, lib.ground_height(g, -3.2, -6.5)), 12, size=2.6)
    lib.explosion((4.0, -12.0, lib.ground_height(g, 4.0, -12.0)), 44, size=3.2)
    lib.flashes([(-10, -30, 8)], [70], energy=90000)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=26, shake=0.05)
    lib.aim_at(cam, root, (0, 0, 1.05))
    lib.follow_front(cam, root, g, 1, frames, ahead=4.6, side=1.2, height=0.5)
    return 1, frames


# 11) 방탄조끼 — 모래주머니 참호 뒤, 조끼를 덮은 레클리스 얼굴
def vest(frames=120):
    g = lib.ground(size=80, noise=0.8, color=(0.07, 0.055, 0.04), detail=100)
    lib.world((0.01, 0.014, 0.022), 1.0)
    lib.fog_box(size=(60, 60, 30), center=(0, 10, 12), density=0.02, color=(0.6, 0.65, 0.75))
    lib.flare((3, 6, 18), (2.5, 7, 9), 1, frames, energy=5000)
    lib.lantern((-1.5, -0.8, 1.2), energy=60)
    root, m = lib.horse(gallop=False, pose_frame=13)
    root.location = (0, 0.6, lib.ground_height(g, 0, 0.6))
    for f, a in [(1, 0.0), (60, 0.02), (120, 0.0)]:
        root.rotation_euler = (-a, 0, math.pi + 0.08)
        root.keyframe_insert("rotation_euler", frame=f)
    lib.vest_on(m)
    lib.sandbags(-2.5, 2.5, -1.2, lib.ground_height(g, 0, -1.2) - 0.05, rows=4)
    lib.flashes([(-14, 30, 10), (12, 40, 12)], [30, 85], energy=60000)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=40)
    lib.aim_at(cam, root, (0, -0.8, 1.2))
    z = lib.ground_height(g, 0, -4.5)
    _cam_keys(cam, [(1, (-0.9, -4.6, z + 1.35)), (frames, (-0.5, -3.8, z + 1.3))])
    return 1, frames


# 12) 하사 계급 — 아침 햇살, 붉은 담요의 노란 계급장과 훈장
def honor(frames=120):
    g = lib.ground(size=80, noise=0.5, color=(0.12, 0.11, 0.06), detail=80)
    lib.world((0.4, 0.38, 0.33), 0.7)
    lib.fog_box(size=(80, 80, 30), center=(0, 20, 12), density=0.012, color=(1.0, 0.9, 0.75))
    lib.sun(rot=(math.radians(68), 0, math.radians(-140)), energy=4.0, color=(1.0, 0.82, 0.6), angle=2)
    root, m = lib.horse(gallop=False, pose_frame=13)
    root.location = (0, 0, lib.ground_height(g, 0, 0))
    root.rotation_euler = (0, 0, math.pi - 0.6)
    lib.blanket_chevrons(m, side=-1)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=42)
    lib.aim_at(cam, root, (-0.2, -0.3, 1.05))
    z = lib.ground_height(g, -2.6, -2.8)
    _cam_keys(cam, [(1, (-3.6, -4.0, z + 1.1)), (frames, (-2.9, -3.4, z + 1.15))])
    return 1, frames


# 13) 전설 — 해 뜨는 언덕을 카메라 쪽으로 달려오는 말, 카메라가 천천히 올라감
def legend(frames=200):
    g = lib.ground(size=200, noise=2.2, color=(0.08, 0.06, 0.04), detail=180)
    lib.world((0.5, 0.35, 0.25), 0.8)
    lib.fog_box(size=(160, 180, 50), center=(0, 30, 18), density=0.018, color=(1.0, 0.75, 0.5))
    lib.sun(rot=(math.radians(84), 0, 0), energy=5.0, color=(1.0, 0.7, 0.45), angle=1.5)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=6, location=(0, -120, 9))
    sun_disk = bpy.context.object
    sun_disk.data.materials.append(lib.mat("SunDisk", (1, 0.8, 0.5), emit=(1.0, 0.75, 0.45), emit_strength=25))
    sun_disk.visible_shadow = False
    root, m = _gallop_toward(frames, g, y0=-3, y1=7.5, speed=0.7)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=32)
    lib.aim_at(cam, root, (0, 0, 1.2))
    z = lib.ground_height(g, 0.8, 11)
    _cam_keys(cam, [(1, (0.9, 11.0, z + 0.5)), (frames, (0.7, 11.5, z + 2.2))])
    return 1, frames


SHOTS = {f.__name__: f for f in [hook_charge, racetrack, stable, crutch, loaded, outpost_wide, climb_front,
                                  climb_front2, shells, blast, vest, honor, legend]}


# 썸네일 배경 — 주황 포화 섬광을 등지고 카메라 쪽으로 달려오는 레클리스 (말 크게, 얼굴 정면)
def thumb(frames=30):
    g = lib.ground(size=120, noise=1.2, color=(0.07, 0.055, 0.04), detail=160)
    _night_battle(g, fog=0.022)
    root, m = lib.horse(gallop=True, speed=1.0)
    lib.ammo_packs(root, m)
    root.location = (0, 0, lib.ground_height(g, 0, 0))
    # 말 뒤 안개 속 주황 섬광 3개 → 말은 실루엣 + 주황 테두리
    lib.flashes([(-3, -14, 3), (5, -20, 5), (-9, -24, 6)], [14, 14, 14], energy=9000, dur=6)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.2, location=(-3, -14, lib.ground_height(g, -3, -14) + 0.6))
    bpy.context.object.data.materials.append(lib.mat("FireSmall", (1, 0.4, 0.1), emit=(1.0, 0.45, 0.12), emit_strength=12))
    lib.smoke((-3, -14, lib.ground_height(g, -3, -14) + 4), radius=4, density=0.25, seed=9)
    lib.flare((4, -4, 16), (4, -4, 15), 1, frames, energy=3000)
    lib.stakes(g, [(-3.0, y) for y in range(-20, 6, 3)])
    lib.rocks(g, n=30, area=(-10, 10, -18, 8), avoid=lambda y: 0)
    cam, _ = lib.camera((0, 0, 0), (0, 0, 0), lens=26)
    lib.aim_at(cam, root, (0, -0.4, 1.0))
    z = lib.ground_height(g, 0.8, 2.9)
    _cam_keys(cam, [(1, (0.8, 2.9, z + 0.3)), (frames, (0.8, 2.9, z + 0.3))])
    return 1, frames


SHOTS["thumb"] = thumb


from shots_ep02 import SHOTS2  # noqa: E402
SHOTS.update(SHOTS2)

from shots_ep03 import SHOTS3  # noqa: E402
SHOTS.update(SHOTS3)

from shots_ep04 import SHOTS4  # noqa: E402
SHOTS.update(SHOTS4)

from shots_ep05 import SHOTS5  # noqa: E402
SHOTS.update(SHOTS5)

from shots_ep06 import SHOTS6  # noqa: E402
SHOTS.update(SHOTS6)

from shots_ep07 import SHOTS7  # noqa: E402
SHOTS.update(SHOTS7)

from shots_ep08 import SHOTS8  # noqa: E402
SHOTS.update(SHOTS8)

from shots_ep09 import SHOTS9  # noqa: E402
SHOTS.update(SHOTS9)

from shots_ep10 import SHOTS10  # noqa: E402
SHOTS.update(SHOTS10)

from shots_ep11 import SHOTS11  # noqa: E402
SHOTS.update(SHOTS11)

from shots_ep12 import SHOTS12  # noqa: E402
SHOTS.update(SHOTS12)
