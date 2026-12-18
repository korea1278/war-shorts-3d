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


_FONT = None


def text_width(text, size):
    """Pretendard Black의 실제 글자 폭(px) — libass와 같은 방식(글꼴 크기 = 위아래 높이)으로 환산"""
    global _FONT
    from fontTools.ttLib import TTFont
    if _FONT is None:
        f = TTFont(os.path.join(FONTS, "Pretendard-Black.otf"))
        hh = f["hhea"]
        _FONT = (f.getBestCmap(), f["hmtx"].metrics, hh.ascent - hh.descent)
    cmap, hmtx, height = _FONT
    units = sum(hmtx.get(cmap.get(ord(ch), ""), (height * 0.9, 0))[0] for ch in text)
    return units * size / height


def fit_size(text, width=980, lo=80, hi=150):
    """한 줄이 width(px)에 꽉 차는 가장 큰 글꼴 크기 (자간 -2 반영)"""
    size = hi
    while size > lo and text_width(text, size) + 2 * len(text) * -1 > width:
        size -= 2
    return size


def _tokens(lines):
    """띄어쓰기로 나누되 [ ] { } 강조 묶음은 한 덩어리로"""
    toks = []
    for ln in lines:
        cur, depth = "", 0
        for ch in ln:
            if ch in "[{":
                depth += 1
            elif ch in "]}":
                depth -= 1
            if ch == " " and depth == 0:
                if cur:
                    toks.append(cur)
                cur = ""
            else:
                cur += ch
        if cur:
            toks.append(cur)
    return toks


def _w(t, size=90):
    return text_width(re.sub(r"[\[\]{}]", "", t), size)


def title_rows(lines, width=980, min_size=90):
    """대본에 적은 2줄이 최소 크기(90)에서도 넘치면 글자를 고르게 다시 나눔 — 2줄, 그래도 넘치면 3줄"""
    if all(_w(l, min_size) <= width for l in lines):
        return lines
    toks = _tokens(lines)
    for n in (2, 3):
        best = None
        import itertools
        for cut in itertools.combinations(range(1, len(toks)), n - 1):
            idx = (0,) + cut + (len(toks),)
            rows = [" ".join(toks[idx[k]:idx[k + 1]]) for k in range(n)]
            m = max(_w(r, min_size) for r in rows)
            if best is None or m < best[0]:
                best = (m, rows)
        if best and best[0] <= width:
            return best[1]
    return best[1]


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
Style: Sub,Pretendard Black,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,-1,0,1,7,3,2,60,60,560,1
Style: Tag,Pretendard Black,44,&H00101010,&H00101010,&H0000D8FF,&H0000D8FF,0,0,0,0,100,100,0,0,3,14,0,7,64,64,480,1
Style: Count,Pretendard Black,190,&H0000D8FF,&H0000D8FF,&H00000000,&H90000000,0,0,0,0,100,100,-2,0,1,10,4,5,40,40,0,1
Style: Punch,Pretendard Black,150,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,-2,0,1,10,4,5,40,40,0,1
Style: Cta,Pretendard Black,68,&H00FFFFFF,&H00FFFFFF,&H001E1EE6,&H001E1EE6,0,0,0,0,100,100,0,0,3,24,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def build_ass(sc, tm, total, subs_data=None):
    ev, srt = [], []
    lines, T = sc["lines"], tm["lines"]
    # 위쪽 어두운 띠 + 제목 (처음부터 끝까지 — 무슨 이야기인지 늘 보이게)
    t1, t2 = sc["title"]
    # 제목 — 글자 수가 편마다 달라도 실제 글꼴 폭을 재서 줄마다 화면 폭(980px)에 꽉 차게 (고정 크기 금지)
    rows = title_rows([t1, t2])
    sizes = [fit_size(re.sub(r"[\[\]{}]", "", t)) for t in rows]
    lo = min(sizes)
    sizes = [min(x, int(lo * 1.3)) for x in sizes]  # 줄끼리 크기 차이는 1.3배까지만
    parts = [f"{{\\fs{z}\\bord{max(6, z // 13)}}}{title_tags(t)}" for z, t in zip(sizes, rows)]
    title_text = "\\N".join(parts)
    band_h = int(110 + sum(sizes) * 1.12 + 40)
    ev.append(f"Dialogue: 0,{ts_ass(0)},{ts_ass(total)},Band,,0,0,0,,{{\\pos(0,0)\\p1}}m 0 0 l 1080 0 l 1080 {band_h} l 0 {band_h}{{\\p0}}")
    ev.append(f"Dialogue: 1,{ts_ass(0)},{ts_ass(total)},Title,,0,0,0,,{{\\fad(150,0)}}{title_text}")
    # 자막: subs.py — 실제 발화 시각 + 한국어 의미 단위 블록 (12~16자, 최대 2줄)
    import subs as SUBS
    sb = SUBS.build(sc["id"]) if subs_data is None else subs_data
    for bk in sb["blocks"]:
        rows = bk["text"].split("\\N")
        z = min(fit_size(r, width=960, lo=60, hi=96) for r in rows)
        ev.append(f"Dialogue: 2,{ts_ass(bk['start'])},{ts_ass(bk['end'])},Sub,,0,0,0,,{{\\fs{z}}}{bk['text']}")
        srt.append((bk["start"], bk["end"], bk["text"].replace("\\N", "\n")))
    for i, l in enumerate(lines):
        s, e = T[i]["start"], T[i]["end"]
        nxt = T[i + 1]["start"] if i + 1 < len(T) else total
        for ov in l.get("ov", []):
            hold = min(nxt, e + 0.5)
            if ov["type"] == "tag":
                ev.append(f"Dialogue: 3,{ts_ass(s)},{ts_ass(nxt - 0.02)},Tag,,0,0,{band_h + 36},,{{\\fad(120,120)}} {ov['text'].replace('|', ' │ ')} ")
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
                    vs = str(v) if ov.get("fmt") == "plain" else format(v, ",")  # 연도는 쉼표 없이
                    ev.append(f"Dialogue: 4,{ts_ass(t0)},{ts_ass(t1_)},Count,,0,0,0,,{{\\pos(540,800)}}{pop}{pre}{vs}{suf}")
            elif ov["type"] == "punch":
                col = "{\\c&H2B2BFF&}" if ov.get("color") == "red" else ""
                at = s + (e - s) * 0.35
                ev.append(f"Dialogue: 4,{ts_ass(at)},{ts_ass(hold)},Punch,,0,0,0,,{{\\pos(540,800)\\fscx60\\fscy60\\t(0,160,\\fscx112\\fscy112)\\t(160,300,\\fscx100\\fscy100)}}{col}{ov['text']}")
            elif ov["type"] == "cta":
                ev.append(f"Dialogue: 4,{ts_ass(s)},{ts_ass(total)},Cta,,0,0,0,,{{\\pos(540,1000)\\fad(200,0)\\t(0,200,\\fscx108\\fscy108)\\t(200,380,\\fscx100\\fscy100)}} 구독 · 좋아요 ")
    return HEAD + "\n".join(ev) + "\n", srt


def build_audio(sc, tm, shots, total, ep_dir, out):
    narr = os.path.join(ep_dir, "audio", "narration.mp3")
    L = lufs(narr)
    loud = json.load(open(os.path.join(AUD, "loudness.json")))
    inputs, filters, labels = [narr], ["[0:a]aresample=48000,aformat=channel_layouts=stereo[n]"], ["[n]"]

    # 대본 "mix"로 소리 크기 조절 (2026-12-18 화면 표준 v2: 소리 바닥을 더 크게, 마지막 -14 LUFS)
    mx = {"bgm": -24, "amb": -30, "sfx": -24, "whoosh": -28, "lufs": -15}
    mx.update(sc.get("mix", {}))

    def add(path, label, gain_db, start, end=None, loop=False, fade=0.8):
        idx = len(inputs)
        inputs.append(path)
        f = f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo"
        if loop and end is not None:
            f += f",aloop=loop=-1:size=2e9,atrim=0:{end - start:.3f}"
            f += f",afade=t=in:d={fade},afade=t=out:st={max(0, end - start - fade):.3f}:d={fade}"
        elif end is not None:  # 효과음 길이 자르기 (대본 fx "dur")
            f += f",atrim=0:{end - start:.3f},afade=t=out:st={max(0, end - start - 0.4):.3f}:d=0.4"
        f += f",volume={gain_db:.1f}dB,adelay={int(start * 1000)}|{int(start * 1000)}[{label}]"
        filters.append(f)
        labels.append(f"[{label}]")

    def line_t(ref):
        if isinstance(ref, str) and ref.startswith("L"):
            return max(0.0, tm["lines"][int(ref[1:])]["start"] - 0.2)
        return float(ref)

    # 배경음악: 나레이션보다 24dB 작게, 구간마다 곡 교체
    bg = [(n if n in loud else "tension", line_t(t)) for n, t in sc["bgm"]]  # 없는 곡 이름은 tension으로 (10편 'march' 오류)
    for k, (name, t0) in enumerate(bg):
        t1 = bg[k + 1][1] + 1.0 if k + 1 < len(bg) else total
        add(os.path.join(AUD, f"{name}.mp3"), f"b{k}", (L + mx["bgm"]) - loud[name], t0, t1, loop=True, fade=1.2)
    # 바탕 소리 앰비언스 (-32dB) — 대본 ambience (기본 바람, 2편은 바다)
    amb = os.path.join(AUD, f"sfx_{sc.get('ambience', 'wind')}.mp3")
    if not os.path.exists(amb):
        amb = os.path.join(AUD, "sfx_wind.mp3")
    al = loud.get(os.path.basename(amb)[:-4]) or lufs(amb)
    add(amb, "wind", (L + mx["amb"]) - al, 0, total, loop=True, fade=1.5)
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
    for li in sc.get("whoosh", (3, 7, 13)):
        if li < len(tm["lines"]):
            add(os.path.join(AUD, "sfx_whoosh.mp3"), f"w{li}", (L + mx["whoosh"]) - loud["sfx_whoosh"], max(0, tm["lines"][li]["start"] - 0.45))
    # 대본에 적은 효과음 (먼 포성 -24dB · 심장 소리 -26dB)
    for i, l in enumerate(sc["lines"]):
        s, e = tm["lines"][i]["start"], tm["lines"][i]["end"]
        for k, fx in enumerate(l.get("fx", [])):
            t = s + (e - s) * fx.get("at", 0)
            if fx["type"] == "artillery":
                add(os.path.join(AUD, "sfx_artillery_far.mp3"), f"a{i}_{k}", (L - 24) - loud["sfx_artillery_far"], t)
            elif fx["type"] == "sfx":  # 대본 sfx_gen으로 만든 효과음 (-24dB)
                sp_ = os.path.join(AUD, f"sfx_{fx['name']}.mp3")
                if os.path.exists(sp_):
                    add(sp_, f"x{i}_{k}", (L + mx["sfx"] + fx.get("db", 0)) - lufs(sp_), t,
                        end=(t + fx["dur"]) if "dur" in fx else None)
            elif fx["type"] == "heartbeat":
                add(os.path.join(AUD, "sfx_heartbeat.mp3"), f"hb{i}", (L - 26) - loud["sfx_heartbeat"], t)
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,"
                   f"apad,atrim=0:{total:.3f},loudnorm=I={mx['lufs']}:TP=-1.5:LRA=11[out]")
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
    # 5) 미리보기 시트 (장면마다 가운데 한 장 — 장면이 하나뿐이면 문장마다 가운데 한 장)
    tiles = []
    pts = [((s["start_frame"] + s["frames"] / 2) / FPS, s["key"]) for s in shots]
    if len(pts) < 2:
        pts = [((l["start"] + l["end"]) / 2, f"L{k:02d}") for k, l in enumerate(tm["lines"])]
    for t, key in pts:
        p = os.path.join(out_dir, f"t_{key}.jpg")
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", final, "-frames:v", "1", "-vf", "scale=270:-1", p])
        tiles.append(p)
    cols = 7
    rows = (len(tiles) + cols - 1) // cols
    cols = min(cols, len(tiles))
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
