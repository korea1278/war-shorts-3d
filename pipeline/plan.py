"""나레이션 시각에 맞춰 장면 길이(프레임)를 정하고, 렌더 서버에 나눠 줄 토막 목록을 만든다.

사용법: python pipeline/plan.py <에피소드 id> [토막당 프레임 수=40]
결과: episodes/<ep>/shots.json, 표준 출력 마지막 줄 = Actions matrix용 JSON
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS = 30
LEAD = 0.2  # 장면은 그 장면 첫 문장보다 0.2초 먼저 바뀐다


def main(ep, chunk=40):
    d = os.path.join(ROOT, "episodes", ep)
    sc = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
    tm = json.load(open(os.path.join(d, "timing.json")))
    starts = []
    for i, l in enumerate(sc["lines"]):
        if l.get("shot"):
            t = 0.0 if not starts else max(0.0, tm["lines"][i]["start"] - LEAD)
            starts.append((l["shot"], t, i))
    shots = []
    gf = 0
    for k, (name, t, li) in enumerate(starts):
        t1 = starts[k + 1][1] if k + 1 < len(starts) else tm["total"]
        f_end = round(t1 * FPS)
        n = max(12, f_end - gf)
        shots.append({"key": f"{k:02d}_{name}", "shot": name, "frames": n, "start_frame": gf, "first_line": li})
        gf += n
    json.dump({"fps": FPS, "total_frames": gf, "shots": shots}, open(os.path.join(d, "shots.json"), "w"),
              ensure_ascii=False, indent=1)
    jobs = []
    for s in shots:
        a = 1
        while a <= s["frames"]:
            b = min(s["frames"], a + chunk - 1)
            if s["frames"] - b < chunk // 3:  # 짧은 꼬리는 앞 토막에 붙임
                b = s["frames"]
            jobs.append({"key": s["key"], "shot": s["shot"], "frames": s["frames"], "a": a, "b": b})
            a = b + 1
    for s in shots:
        print(f'{s["key"]:<18} {s["frames"]:>4}프레임 ({s["frames"] / FPS:.1f}초)', file=sys.stderr)
    print(f"전체 {gf}프레임 ({gf / FPS:.1f}초) · 렌더 토막 {len(jobs)}개", file=sys.stderr)
    print(json.dumps(jobs, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40)
