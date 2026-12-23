"""실사풍(플로우 Veo) 컷을 나레이션에 맞춰 잇는 드라마 쇼츠 합치기.
사용법: python pipeline/drama.py <에피소드> <컷 폴더(c1.mp4…)> <출력 mp4>
episodes/<ep>/edit.json: cuts[{src,in,speed,crop,shift}], subs[문장별 자막 끊기], fades{컷 번호: 초}
"""
import json, os, subprocess, sys
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assemble as A, subs as S
ep, cdir, out = sys.argv[1:4]
D = os.path.join(A.ROOT, "episodes", ep)
sc, tm, ed = (json.load(open(os.path.join(D, f), encoding="utf-8")) for f in ("script.json", "timing.json", "edit.json"))
sc["title"] = ed.get("title", sc["title"])  # 제목만 고칠 때 목소리를 다시 만들지 않게
for _k, _v in ed.get("tags", {}).items(): sc["lines"][int(_k) - 1].setdefault("ov", []).append({"type": "tag", "text": _v})
FPS, W, H, total = 30, 1080, 1920, tm["total"]
# 자막: 낱말 발화 시각 + 정해 둔 끊기
says = [l["say"] for l in sc["lines"]]
ct = S.fill_gaps(S.char_times_from_alignment(D, says), tm["lines"])
bl = []
for i, l in enumerate(sc["lines"]):
    ws = S.display_word_times(l.get("t", l["say"]), says[i], ct[i]); k = 0
    for grp in ed["subs"][i]:
        n = len(grp.split()); g = ws[k:k + n]; k += n
        assert S.norm("".join(w for w, _ in g)) == S.norm(grp), (grp, g)
        assert len(grp) <= 18, grp
        bl.append({"text": grp, "start": g[0][1][0], "end": g[-1][1][1]})
    assert k == len(ws)
for k, b in enumerate(bl):
    b["start"] = max(0, b["start"] - .05)
    n = bl[k + 1]["start"] - .05 if k + 1 < len(bl) else total
    b["end"] = n - .02 if n - b["end"] < .5 else b["end"] + .15
ass, srt = A.build_ass(sc, tm, total, {"blocks": bl})
ass = ass.rstrip() + f"\nDialogue: 4,{A.ts_ass(bl[-1]['end'] + .1)},{A.ts_ass(total)},Cta,,0,0,0,,{{\\pos(540,1330)\\fad(250,0)}} 구독 · 좋아요 \n"
ap = out[:-4] + ".ass"; open(ap, "w", encoding="utf-8").write(ass)
with open(out[:-4] + ".srt", "w", encoding="utf-8") as f:
    for i, (a, b, t) in enumerate(srt, 1): f.write(f"{i}\n{A.ts_srt(a)} --> {A.ts_srt(b)}\n{t}\n\n")
# 화면
st = [0.0] + [round(l["start"] - .1, 3) for l in tm["lines"][1:]] + [total]
N = round(total * FPS)
def load(c, dur):
    v = cv2.VideoCapture(os.path.join(cdir, c["src"])); r = v.get(cv2.CAP_PROP_FPS); i = -1; cur = None
    last = int(v.get(cv2.CAP_PROP_FRAME_COUNT)) - 1; k = 0
    while True:
        want = min(last, int((c.get("in", 0) + k / FPS * c.get("speed", 1)) * r))
        while i < want:
            ok, f = v.read()
            if not ok: break
            cur, i = f, i + 1
        g = cur
        if "crop" in c:
            w, h, x, y = c["crop"]; g = cv2.resize(g[y:y + h, x:x + w], (W, H), interpolation=cv2.INTER_CUBIC)
        if "zoom" in c:
            z = 1 + c["zoom"] * k / (dur * FPS); g = cv2.warpAffine(g, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H * .55 * (1 - z)]]), (W, H), flags=cv2.INTER_LINEAR)
        s = c.get("shift", 0)
        if s:
            top = cv2.GaussianBlur(cv2.flip(g[:s], 0), (0, 0), 12); g = np.vstack([top, g[:H - s]])
        k += 1; yield g
base = out[:-4] + "_v.mp4"
p = subprocess.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt bgr24 -s {W}x{H} -r {FPS} -i - -vf ass={ap}:fontsdir={A.FONTS} -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p {base}".split(), stdin=subprocess.PIPE)
prev = None; ci = -1
for n in range(N):
    t = n / FPS
    while ci + 1 < len(ed["cuts"]) and t >= st[ci + 1]:
        ci += 1; prev = gen if ci else None
        gen = load(ed["cuts"][ci], st[ci + 1] - st[ci])
    f = next(gen); fd = ed.get("fades", {}).get(str(ci + 1), 0)
    if fd and prev and t - st[ci] < fd:
        a = (t - st[ci]) / fd; f = cv2.addWeighted(f, a, next(prev), 1 - a, 0)
    if total - t < .6: f = cv2.convertScaleAbs(f, alpha=max(0, (total - t) / .6))
    p.stdin.write(f.tobytes())
p.stdin.close(); assert p.wait() == 0
# 소리: 나레이션 -20.5 LUFS 기준
au = os.path.join(A.ROOT, "assets", "audio")
wv = ed.get("wind", [1, 1, 1, 1, .12, 1, .25, .25])  # 컷마다 바람 소리 비율
we = "+".join(f"{v}*between(t,{st[i]},{st[i + 1] - .001})" for i, v in enumerate(wv))
wind = f"[2:a]volume=-21dB,volume='{we}':eval=frame[w];"
fl = (f"[0:a]apad,atrim=0:{total},asplit[n][k];[1:a]volume=-20dB,atrim=0:{total},afade=t=in:d=2,afade=t=out:st={total-2}:d=2[b0];"
      f"[b0][k]sidechaincompress=threshold=0.03:ratio=2.5:attack=80:release=600[b];" + wind +
      f"[n][b][w]amix=inputs=3:normalize=0,atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,volume=2.6dB,alimiter=limit=0.84:level=0[o]")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(D, "audio/narration.mp3"), "-i", f"{au}/somber.mp3", "-stream_loop", "-1", "-i", f"{au}/sfx_wind.mp3",
    "-i", base, "-filter_complex", fl, "-map", "3:v", "-map", "[o]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
os.remove(base); print("완성", out, total)
