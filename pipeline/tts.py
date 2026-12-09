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


def hooves():
    out = os.path.join(ROOT, "assets", "audio", "sfx_hooves.mp3")
    if os.path.exists(out):
        return
    r = post("https://api.elevenlabs.io/v1/sound-generation", {
        "text": "a single horse galloping fast on hard dirt ground, close, steady rhythmic hoofbeats, no music, no voices",
        "duration_seconds": 6, "prompt_influence": 0.6})
    open(out, "wb").write(r.content)
    print("말발굽 효과음 생성", flush=True)


def main(ep):
    d = os.path.join(ROOT, "episodes", ep)
    sc = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
    lines = [l["say"].strip() for l in sc["lines"]]
    text = " ".join(lines)
    sig = hashlib.sha1(json.dumps([text, sc["voice"], sc["model"]], ensure_ascii=False).encode()).hexdigest()[:12]
    adir = os.path.join(d, "audio")
    os.makedirs(adir, exist_ok=True)
    tpath = os.path.join(d, "timing.json")
    if os.path.exists(tpath) and json.load(open(tpath)).get("sig") == sig and os.path.exists(os.path.join(adir, "narration.mp3")):
        print("나레이션 그대로 사용 (대본 변경 없음)", flush=True)
    else:
        if not KEY:
            raise SystemExit("ELEVENLABS_API_KEY 가 없습니다 (저장소 Settings → Secrets)")
        st = {"stability": 0.5, "similarity_boost": 0.78, "use_speaker_boost": True}
        r = post(f"https://api.elevenlabs.io/v1/text-to-speech/{sc['voice']}/with-timestamps",
                 {"text": text, "model_id": sc["model"], "voice_settings": st},
                 params={"output_format": "mp3_44100_128"})
        js = r.json()
        open(os.path.join(adir, "narration.mp3"), "wb").write(base64.b64decode(js["audio_base64"]))
        al = js.get("normalized_alignment") or js["alignment"]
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
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    os.path.join(adir, "narration.mp3")], capture_output=True, text=True).stdout.strip())
        json.dump({"sig": sig, "audio_sec": round(dur, 3), "lines": spans,
                   "total": round(max(dur, spans[-1]["end"]) + float(sc.get("tail", 1.5)), 3)},
                  open(tpath, "w"), ensure_ascii=False, indent=1)
        print("나레이션 생성", round(dur, 2), "초", flush=True)
    hooves()


if __name__ == "__main__":
    main(sys.argv[1])
