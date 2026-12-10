"""3D 장면 프레임 + 나레이션 + 배경음악 + 효과음 + 자막을 합쳐 최종 쇼츠 MP4를 만든다.

사용법: python pipeline/assemble.py <에피소드 id> <프레임 폴더(out/frames)> <출력 폴더>
프레임 폴더 구조: <프레임 폴더>/<장면 key>/<장면 이름>_0001.png …
결과: <출력>/<ep>.mp4 · <ep>.srt · overlay.ass · sheet.jpg
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, "assets", "audio")
FONTS = os.path.join(ROOT, "assets", "fonts")
FPS = 30


def run(cmd):
    print("$", " ".join(cmd)[:300], flush=True)
    subprocess.run(cmd, check=True)


def lufs(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else -20.0


def ts_ass(t):
    t = max(0.0, t)
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ts_srt(t):
    t = max(0.0, t)
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def chunks(text, limit=15):
    words, out, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > limit:
            out.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out


def title_tags(s):
    """[빨강] {노랑} 표기를 ASS 색 태그로"""
    s = re.sub(r"\[(.+?)\]", r"{\\c&H2B2BFF&}\1{\\c&HFFFFFF&}", s)
    s = re.sub(r"\{([^\\].*?)\}", r"{\\c&H00D8FF&}\1{\\c&HFFFFFF&}", s)
    return s


HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Band,Pretendard Black,10,&H66000000,&H66000000,&H66000000,&H66000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Title,Pretendard Black,72,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,-2,0,1,6,3,8,30,30,110,1
Style: Sub,Pretendard Black,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,-1,0,1,7,3,2,60,60,560,1
Style: Tag,Pretendard Black,44,&H00101010,&H00101010,&H0000D8FF,&H0000D8FF,0,0,0,0,100,100,0,0,3,14,0,7,64,64,480,1
Style: Count,Pretendard Black,190,&H0000D8FF,&H0000D8FF,&H00000000,&H90000000,0,0,0,0,100,100,-2,0,1,10,4,5,40,40,0,1
Style: Punch,Pretendard Black,150,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,-2,0,1,10,4,5,40,40,0,1
Style: Cta,Pretendard Black,68,&H00FFFFFF,&H00FFFFFF,&H001E1EE6,&H001E1EE6,0,0,0,0,100,100,0,0,3,24,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def build_ass(sc, tm, total):
    ev, srt = [], []
    lines, T = sc["lines"], tm["lines"]
    # 위쪽 어두운 띠 + 제목 (처음부터 끝까지 — 무슨 이야기인지 늘 보이게)
    ev.append(f"Dialogue: 0,{ts_ass(0)},{ts_ass(total)},Band,,0,0,0,,{{\\pos(0,0)\\p1}}m 0 0 l 1080 0 l 1080 440 l 0 440{{\\p0}}")
    t1, t2 = sc["title"]
    # 제목 2줄을 화면 폭(약 980px)에 꽉 차게: Pretendard Black은 72pt에서 한글 한 자가 약 48px
    plain = [re.sub(r"[\[\]{}]", "", t) for t in (t1, t2)]
    w72 = max(sum(20 if ch == " " else 48 for ch in t) for t in plain)
    fs = max(80, min(132, int(72 * 980 / w72)))
    ev.append(f"Dialogue: 1,{ts_ass(0)},{ts_ass(total)},Title,,0,0,0,,{{\\fad(150,0)\\fs{fs}\\bord{max(6, fs // 13)}}}{title_tags(t1)}\\N{title_tags(t2)}")
    for i, l in enumerate(lines):
        s, e = T[i]["start"], T[i]["end"]
        nxt = T[i + 1]["start"] if i + 1 < len(T) else total
        text = l.get("t", l["say"])
        cs = chunks(text)
        n = sum(len(c) for c in cs)
        cur = s
        for k, c in enumerate(cs):
            dur = (e - s) * len(c) / n
            end = cur + dur if k < len(cs) - 1 else min(nxt - 0.02, e + 0.25)
            ev.append(f"Dialogue: 2,{ts_ass(cur)},{ts_ass(end)},Sub,,0,0,0,,{c}")
            srt.append((cur, end, c))
            cur += dur
        for ov in l.get("ov", []):
            hold = min(nxt, e + 0.5)
            if ov["type"] == "tag":
                ev.append(f"Dialogue: 3,{ts_ass(s)},{ts_ass(nxt - 0.02)},Tag,,0,0,0,,{{\\fad(120,120)}} {ov['text'].replace('|', ' │ ')} ")
            elif ov["type"] == "count":
                a, b = ov["from"], ov["to"]
                span = max(0.8, (e - s) * 0.6)
                steps = 24
                pre, suf = ov.get("pre", ""), ov.get("suf", "")
                for k in range(steps + 1):
                    x = k / steps
                    v = round(a + (b - a) * (1 - (1 - x) ** 3))
                    t0 = s + span * k / (steps + 1)
                    t1_ = s + span * (k + 1) / (steps + 1) if k < steps else hold
                    pop = "{\\t(0,120,\\fscx115\\fscy115)\\t(120,260,\\fscx100\\fscy100)}" if k == steps else ""
                    ev.append(f"Dialogue: 4,{ts_ass(t0)},{ts_ass(t1_)},Count,,0,0,0,,{{\\pos(540,800)}}{pop}{pre}{v:,}{suf}")
            elif ov["type"] == "punch":
                col = "{\\c&H2B2BFF&}" if ov.get("color") == "red" else ""
                at = s + (e - s) * 0.35
                ev.append(f"Dialogue: 4,{ts_ass(at)},{ts_ass(hold)},Punch,,0,0,0,,{{\\pos(540,800)\\fscx60\\fscy60\\t(0,160,\\fscx112\\fscy112)\\t(160,300,\\fscx100\\fscy100)}}{col}{ov['text']}")
            elif ov["type"] == "cta":
                ev.append(f"Dialogue: 4,{ts_ass(s)},{ts_ass(total)},Cta,,0,0,0,,{{\\pos(540,1180)\\fad(200,0)\\t(0,200,\\fscx108\\fscy108)\\t(200,380,\\fscx100\\fscy100)}} 구독 · 좋아요 ")
    return HEAD + "\n".join(ev) + "\n", srt


def build_audio(sc, tm, shots, total, ep_dir, out):
    narr = os.path.join(ep_dir, "audio", "narration.mp3")
    L = lufs(narr)
    loud = json.load(open(os.path.join(AUD, "loudness.json")))
    inputs, filters, labels = [narr], ["[0:a]aresample=48000,aformat=channel_layouts=stereo[n]"], ["[n]"]

    def add(path, label, gain_db, start, end=None, loop=False, fade=0.8):
        idx = len(inputs)
        inputs.append(path)
        f = f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo"
        if loop and end is not None:
            f += f",aloop=loop=-1:size=2e9,atrim=0:{end - start:.3f}"
            f += f",afade=t=in:d={fade},afade=t=out:st={max(0, end - start - fade):.3f}:d={fade}"
        f += f",volume={gain_db:.1f}dB,adelay={int(start * 1000)}|{int(start * 1000)}[{label}]"
        filters.append(f)
        labels.append(f"[{label}]")

    def line_t(ref):
        if isinstance(ref, str) and ref.startswith("L"):
            return max(0.0, tm["lines"][int(ref[1:])]["start"] - 0.2)
        return float(ref)

    # 배경음악: 나레이션보다 24dB 작게, 구간마다 곡 교체
    bg = [(n, line_t(t)) for n, t in sc["bgm"]]
    for k, (name, t0) in enumerate(bg):
        t1 = bg[k + 1][1] + 1.0 if k + 1 < len(bg) else total
        add(os.path.join(AUD, f"{name}.mp3"), f"b{k}", (L - 24) - loud[name], t0, t1, loop=True, fade=1.2)
    # 바람 소리 앰비언스 (-32dB)
    add(os.path.join(AUD, "sfx_wind.mp3"), "wind", (L - 32) - loud["sfx_wind"], 0, total, loop=True, fade=1.5)
    # 말발굽: 달리는 장면 동안 (-25dB)
    hp = os.path.join(AUD, "sfx_hooves.mp3")
    if os.path.exists(hp):
        hl = lufs(hp)
        gallop = {"hook_charge", "racetrack", "climb_front", "climb_front2", "blast", "legend", "outpost_wide"}
        for s in shots:
            if s["shot"] in gallop:
                t0 = s["start_frame"] / FPS
                add(hp, f"h{s['key'][:2]}", (L - 25) - hl, t0, t0 + s["frames"] / FPS, loop=True, fade=0.4)
    # 장면 큰 전환에만 낮은 스윕 (-28dB)
    for li in (3, 7, 13):
        add(os.path.join(AUD, "sfx_whoosh.mp3"), f"w{li}", (L - 28) - loud["sfx_whoosh"], max(0, tm["lines"][li]["start"] - 0.45))
    # 대본에 적은 효과음 (먼 포성 -24dB · 심장 소리 -26dB)
    for i, l in enumerate(sc["lines"]):
        s, e = tm["lines"][i]["start"], tm["lines"][i]["end"]
        for k, fx in enumerate(l.get("fx", [])):
            t = s + (e - s) * fx.get("at", 0)
            if fx["type"] == "artillery":
                add(os.path.join(AUD, "sfx_artillery_far.mp3"), f"a{i}_{k}", (L - 24) - loud["sfx_artillery_far"], t)
            elif fx["type"] == "heartbeat":
                add(os.path.join(AUD, "sfx_heartbeat.mp3"), f"hb{i}", (L - 26) - loud["sfx_heartbeat"], t)
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,"
                   f"apad,atrim=0:{total:.3f},loudnorm=I=-15:TP=-1.5:LRA=11[out]")
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p in inputs:
        cmd += ["-i", p]
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-ar", "48000", out]
    run(cmd)


def main(ep, frames_dir, out_dir):
    ep_dir = os.path.join(ROOT, "episodes", ep)
    sc = json.load(open(os.path.join(ep_dir, "script.json"), encoding="utf-8"))
    tm = json.load(open(os.path.join(ep_dir, "timing.json")))
    plan = json.load(open(os.path.join(ep_dir, "shots.json")))
    shots = plan["shots"]
    total = plan["total_frames"] / FPS
    os.makedirs(out_dir, exist_ok=True)
    # 1) 장면별 프레임 → 영상 조각 → 이어 붙이기
    lst = os.path.join(out_dir, "concat.txt")
    with open(lst, "w") as f:
        for s in shots:
            seg = os.path.join(out_dir, f"seg_{s['key']}.mp4")
            src = os.path.join(frames_dir, s["key"], f"{s['shot']}_%04d.png")
            have = len([x for x in os.listdir(os.path.join(frames_dir, s["key"])) if x.endswith(".png")])
            if have != s["frames"]:
                raise SystemExit(f"프레임 수가 맞지 않음: {s['key']} {have}/{s['frames']}")
            run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", "1", "-i", src,
                 "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", seg])
            f.write(f"file '{os.path.abspath(seg)}'\n")
    video = os.path.join(out_dir, "video.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video])
    # 2) 자막·제목·숫자 카운터
    ass, srt = build_ass(sc, tm, total)
    ass_p = os.path.join(out_dir, "overlay.ass")
    open(ass_p, "w", encoding="utf-8").write(ass)
    with open(os.path.join(out_dir, f"{ep}.srt"), "w", encoding="utf-8") as f:
        for k, (a, b, t) in enumerate(srt, 1):
            f.write(f"{k}\n{ts_srt(a)} --> {ts_srt(b)}\n{t}\n\n")
    # 3) 소리
    mix = os.path.join(out_dir, "mix.wav")
    build_audio(sc, tm, shots, total, ep_dir, mix)
    # 4) 합치기
    final = os.path.join(out_dir, f"{ep}.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", video, "-i", mix,
         "-vf", f"ass={ass_p}:fontsdir={FONTS}", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final])
    # 5) 미리보기 시트 (장면마다 가운데 한 장)
    tiles = []
    for s in shots:
        t = (s["start_frame"] + s["frames"] / 2) / FPS
        p = os.path.join(out_dir, f"t_{s['key']}.jpg")
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", final, "-frames:v", "1", "-vf", "scale=270:-1", p])
        tiles.append(p)
    cols = 7
    rows = (len(tiles) + cols - 1) // cols
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p in tiles:
        cmd += ["-i", p]
    lay = "|".join(f"{(k % cols) * 270}_{(k // cols) * 480}" for k in range(len(tiles)))
    cmd += ["-filter_complex", f"{''.join(f'[{k}]' for k in range(len(tiles)))}xstack=inputs={len(tiles)}:layout={lay}:fill=black",
            os.path.join(out_dir, "sheet.jpg")]
    run(cmd)
    print("완성", final, round(total, 2), "초", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
