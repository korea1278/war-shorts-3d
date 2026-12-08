# war-shorts-3d — 격전의 지도 3D 쇼츠 (세로 1080×1920)

사용자는 PC방에서 작업한다. 로컬 설치를 요구하지 말고 렌더는 전부 GitHub Actions에서 한다. 답변은 항상 한국어로.

## 구조
- `blender/lib.py` 공용 도구 (안개·땅·빛·카메라·말·탄약 상자·바위·철조망·포연)
- `blender/shots.py` 장면 함수 (`SHOTS` 표)
- `blender/render_shot.py` 장면 하나 렌더 (`--still`·`--range`·`--res`·`--samples`·`--frames`)
- `assets/models/` 3D 모델 (출처는 `LICENSES.md` — CC0·상업 이용 가능한 것만)
- Actions `render-3d.yml` (입력 shot·frames·samples·res·chunks): 여러 서버가 프레임을 나눠 렌더 → MP4 → Releases, 미리보기 시트 `previews/<shot>/sheet.jpg` 커밋

## 블렌더
- pip 패키지 `bpy==4.5.*` (Python 3.11). 블렌더 프로그램 설치 없음
- 세션에서 시험: `uv venv -p 3.11` + `bpy==4.5.*` → `python blender/render_shot.py -- climb out --still 1,60 --res 25 --samples 16`
- ⚠️ 작업 폴더에 `inspect.py` 같은 표준 모듈 이름의 파일을 두지 말 것 (bpy가 잘못 불러와 "InitGoogleLogging twice"로 죽음)
- 말 모델은 원본 머리가 -Y — `lib.horse()`가 180도 돌려 +Y로 달리게 함. 회전 모드가 쿼터니언이라 `rotation_mode = "XYZ"`로 바꾼 뒤 돌린다
- 꼭짓점 부모(VERTEX)는 부모 크기를 물려받지 않음 — 월드 크기 그대로 쓴다

## 쇼츠 규칙 (격전의 지도와 공통)
- 목소리: 일레븐랩스 승현 `0mlAtfsvMzFpppUuNWkV` · eleven_v3 (키는 Secrets `ELEVENLABS_API_KEY`)
- 자막 숫자는 숫자로 표시, 나레이션(TTS)은 한글 발음
- 1편 대본: war-docu `shorts/쇼츠_시리즈1_계획표와_대본.md`
