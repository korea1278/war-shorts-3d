"""1편 레클리스 3D 장면들. 각 함수는 장면을 만들고 (시작 프레임, 끝 프레임)을 돌려준다."""
import math

import lib


def climb(frames=120):
    """포탄이 쏟아지는 안개 낀 비탈길을 혼자 오르는 레클리스 (역광 실루엣)"""
    g = lib.ground(size=140, slope=0.28, noise=1.6, color=(0.075, 0.06, 0.045), detail=220)
    lib.world((0.03, 0.035, 0.045), 1.0)
    lib.fog_box(size=(120, 140, 50), center=(0, 20, 18), density=0.035, color=(0.72, 0.75, 0.8))
    # 언덕 위쪽(+Y)에서 비치는 차가운 새벽 역광 → 말은 실루엣 + 테두리 빛
    lib.sun(rot=(math.radians(55), 0, math.radians(180)), energy=4.0, color=(0.85, 0.9, 1.0), angle=4)
    # 아래쪽 포화 불빛 (약하게)
    lib.area((-6, -4, 1.5), (math.radians(70), 0, math.radians(-30)), energy=300, size=6, color=(1.0, 0.55, 0.3))

    root, m = lib.horse(heading_deg=0, length=2.3, gallop=True, speed=0.75)
    lib.ammo_packs(root, m)
    # 비탈길을 위로 (카메라에서 멀어지며 오른쪽 위로)
    path = [(-1.5, -2.0), (0.2, 4.0), (1.4, 10.0), (2.0, 16.0)]
    lib.move_along(root, path, 1, frames, g=g)

    # 길 옆 바위·말뚝 철조망·포연
    lib.rocks(g, n=60, area=(-14, 14, -8, 34), avoid=lambda y: -1.5 + 3.5 * min(1, max(0, (y + 2) / 18)))
    lib.stakes(g, [(-4.5, y) for y in range(-6, 30, 3)])
    lib.smoke((-10, 24, lib.ground_height(g, -10, 24) + 4), radius=5, seed=1)
    lib.smoke((9, 30, lib.ground_height(g, 9, 30) + 4), radius=6, seed=2)
    # 포탄 섬광 (안개 속 먼 곳)
    lib.flashes(
        [(-14, 28, 14), (12, 34, 18), (-4, 46, 22), (16, 22, 12)],
        [18, 47, 76, 101],
    )
    # 카메라: 말 뒤 아래에서 올려다보며 따라감 (말을 겨누는 빈 물체를 말에 붙임)
    import bpy
    aim = bpy.data.objects.new("Aim", None)
    bpy.context.collection.objects.link(aim)
    aim.parent = root
    aim.location = (0.0, 2.5, 1.5)
    cam, tgt = lib.camera((0, 0, 0), (0, 0, 0), lens=26, shake=0.015)
    cam.constraints.clear()
    tr = cam.constraints.new("TRACK_TO"); tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
    # 카메라 위치: 말 경로를 4.5m 뒤·1.4m 왼쪽에서 따라감 (지면 + 0.7m 낮은 시점)
    for f in range(1, frames + 1, 10):
        bpy.context.scene.frame_set(f)
        p = root.matrix_world.translation
        cx, cy = p.x - 0.9, p.y - 3.4
        cam.location = (cx, cy, lib.ground_height(g, cx, cy) + 0.55)
        cam.keyframe_insert("location", frame=f)
    return 1, frames


SHOTS = {"climb": climb}
