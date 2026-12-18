"""나레이션(일레븐랩스) + 말발굽 효과음 만들기 — GitHub Actions에서 실행.

사용법: python pipeline/tts.py <에피소드 id>
결과:
  episodes/<ep>/audio/narration.mp3   대본 전체를 한 번에 읽은 통파일 (문장마다 따로 만들지 않음)
  episodes/<ep>/timing.json           문장별 시작·끝 시각(초) + 전체 길이
  assets/audio/sfx_hooves.mp3         말발굽 효과음 (없을 때만 한 번 생성)
이미 만든 나레이션은 대본이 바뀌지 않았으면 다시 만들지 않는다 (서명 비교).
"""
import base64
import hashlib
import json
import os
import subprocess
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get("ELEVENLABS_API_KEY", "")


def post(url, body, params=None, tries=4):
    for i in range(tries):
        r = requests.post(url, json=body, params=params or {}, headers={"xi-api-key": KEY}, timeout=300)
        if r.status_code == 200:
            return r
        print("일레븐랩스 오류", r.status_code, r.text[:300], flush=True)
        if r.status_code in (401, 402, 403, 404, 422):
            break
        time.sleep(5 * (i + 1))
    raise SystemExit(f"일레븐랩스 호출 실패: {url}")


def gen_sfx(sc):
    """대본 script.json의 sfx_gen {이름: 설명} → assets/audio/sfx_<이름>.mp3 (없을 때만 한 번 생성)"""
    for name, prompt in (sc.get("sfx_gen") or {}).items():
        out = os.path.join(ROOT, "assets", "audio", f"sfx_{name}.mp3")
        if os.path.exists(out):
            continue
        r = post("https://api.elevenlabs.io/v1/sound-generation", {"text": prompt, "duration_seconds": 10, "prompt_influence": 0.5})
        open(out, "wb").write(r.content)
        print("효과음 생성:", name, flush=True)


def hooves():
    out = os.path.join(ROOT, "assets", "audio", "sfx_hooves.mp3")
    if os.path.exists(out):
        return
    r = post("https://api.elevenlabs.io/v1/sound-generation", {
        "text": "a single horse galloping fast on hard dirt ground, close, steady rhythmic hoofbeats, no music, no voices",
        "duration_seconds": 6, "prompt_influence": 0.6})
    open(out, "wb").write(r.content)
    print("말발굽 효과음 생성", flush=True)


def tighten(adir, spans, keep=0.32, min_sil=0.4):
    """문장 사이 긴 쉼(0.4초 넘는 무음)을 0.32초로 줄여 쇼츠 길이를 줄이고, 문장 시각도 같이 옮긴다"""
    raw = os.path.join(adir, "narration_raw.mp3")
    r = subprocess.run(["ffmpeg", "-nostats", "-i", raw, "-af", "silencedetect=noise=-38dB:d=0.25", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    import re
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
    cuts = []  # (자를 시작, 자를 끝)
    for a, b in zip(st, en):
        if b - a > min_sil:
            m = (a + b) / 2
            cuts.append((m - (b - a) / 2 + keep / 2, m + (b - a) / 2 - keep / 2))
    def remap(t):
        out = t
        for a, b in cuts:
            if t >= b:
                out -= (b - a)
            elif t > a:
                out -= (t - a)
        return round(max(0.0, out), 3)
    keeps, cur = [], 0.0
    for a, b in cuts:
        keeps.append((cur, a)); cur = b
    keeps.append((cur, None))
    parts = "".join(f"[0:a]atrim={a:.3f}" + (f":{b:.3f}" if b else "") + f",asetpts=PTS-STARTPTS[p{i}];" for i, (a, b) in enumerate(keeps))
    filt = parts + "".join(f"[p{i}]" for i in range(len(keeps))) + f"concat=n={len(keeps)}:v=0:a=1[o]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-filter_complex", filt, "-map", "[o]", "-b:a", "192k",
                    os.path.join(adir, "narration.mp3")], check=True)
    print(f"쉼 줄이기: {len(cuts)}곳, {sum(b - a for a, b in cuts):.1f}초 단축", flush=True)
    return [{"start": remap(x["start"]), "end": remap(x["end"])} for x in spans], remap


def main(ep):
    d = os.path.join(ROOT, "episodes", ep)
    sc = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
    lines = [l["say"].strip() for l in sc["lines"]]
    text = " ".join(lines)
    sig = hashlib.sha1(json.dumps([text, sc["voice"], sc["model"]], ensure_ascii=False).encode()).hexdigest()[:12]
    adir = os.path.join(d, "audio")
    os.makedirs(adir, exist_ok=True)
    tpath = os.path.join(d, "timing.json")
    raw = os.path.join(adir, "narration_raw.mp3")
    old = json.load(open(tpath)) if os.path.exists(tpath) else {}
    if old.get("sig") == sig and not os.path.exists(raw) and os.path.exists(os.path.join(adir, "narration.mp3")):
        os.rename(os.path.join(adir, "narration.mp3"), raw)  # 예전 실행이 만든 원본
        old["raw_lines"] = old.get("raw_lines") or old["lines"]
    if old.get("sig") == sig and os.path.exists(raw):
        print("나레이션 그대로 사용 (대본 변경 없음)", flush=True)
        spans = old["raw_lines"]
    else:
        if not KEY:
            raise SystemExit("ELEVENLABS_API_KEY 가 없습니다 (저장소 Settings → Secrets)")
        st = {"stability": 0.5, "similarity_boost": 0.78, "use_speaker_boost": True}
        r = post(f"https://api.elevenlabs.io/v1/text-to-speech/{sc['voice']}/with-timestamps",
                 {"text": text, "model_id": sc["model"], "voice_settings": st},
                 params={"output_format": "mp3_44100_128"})
        js = r.json()
        open(raw, "wb").write(base64.b64decode(js["audio_base64"]))
        al = js.get("normalized_alignment") or js["alignment"]
        json.dump({"chars": al["characters"], "starts": al["character_start_times_seconds"],
                   "ends": al["character_end_times_seconds"]}, open(os.path.join(d, "alignment_raw.json"), "w"), ensure_ascii=False)
        chars, t0s, t1s = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
        # 글자 위치 → 문장 경계 (공백 1칸으로 이어 붙였으므로 누적 길이로 찾음)
        joined = "".join(chars)
        spans, pos = [], 0
        for ln in lines:
            k = joined.find(ln[:6], pos)
            if k < 0:
                k = pos
            e = min(len(chars) - 1, k + len(ln) - 1)
            spans.append({"start": round(t0s[k], 3), "end": round(t1s[e], 3)})
            pos = e + 1
        print("나레이션 생성", flush=True)
    kp = float(sc.get("pause", 0.32))  # 화면 표준 v2: 문장 사이 쉼을 더 짧게 (참고 영상은 거의 안 쉼)
    lines_t, remap = tighten(adir, spans, keep=kp, min_sil=max(0.3, kp + 0.1))
    # 글자별 발화 시각(자막 싱크용)도 쉼 줄인 오디오 기준으로 옮겨 저장 — subs.py가 사용
    rawal = os.path.join(d, "alignment_raw.json")
    if os.path.exists(rawal):
        a = json.load(open(rawal, encoding="utf-8"))
        json.dump({"chars": a["chars"], "starts": [remap(x) for x in a["starts"]], "ends": [remap(x) for x in a["ends"]]},
                  open(os.path.join(d, "alignment.json"), "w"), ensure_ascii=False)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                os.path.join(adir, "narration.mp3")], capture_output=True, text=True).stdout.strip())
    json.dump({"sig": sig, "audio_sec": round(dur, 3), "lines": lines_t, "raw_lines": spans,
               "total": round(max(dur, lines_t[-1]["end"]) + float(sc.get("tail", 1.5)), 3)},
              open(tpath, "w"), ensure_ascii=False, indent=1)
    print("나레이션 길이", round(dur, 2), "초", flush=True)
    hooves()
    gen_sfx(sc)


if __name__ == "__main__":
    main(sys.argv[1])
