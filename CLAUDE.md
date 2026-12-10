# war-shorts-3d — 격전의 지도 3D 쇼츠 (세로 1080×1920)

사용자는 PC방에서 작업한다. 로컬 설치를 요구하지 말고 렌더는 전부 GitHub Actions에서 한다. 답변은 항상 한국어로.

## 구조
- `blender/lib.py` 공용 도구 (안개·땅·빛·카메라·말·탄약 상자·바위·철조망·포연)
- `blender/shots.py` 장면 함수 (`SHOTS` 표)
- `blender/render_shot.py` 장면 하나 렌더 (`--still`·`--range`·`--res`·`--samples`·`--frames`)
- `assets/models/` 3D 모델 (출처는 `LICENSES.md` — CC0·상업 이용 가능한 것만)
- Actions `render-3d.yml` (입력 shot·frames·samples·res·chunks): 여러 서버가 프레임을 나눠 렌더 → MP4 → Releases, 미리보기 시트 `previews/<shot>/sheet.jpg` 커밋

## 쇼츠 한 편 만들기 (Actions `make-short.yml`, 입력 episode)
1. `episodes/<ep>/script.json` — 문장(`say` 나레이션 한글 발음 · `t` 자막 숫자 표기) · 장면(`shot`) · 화면 글자(`ov`: tag·count·punch·cta) · 효과음(`fx`) · 배경음악 구간(`bgm`)
2. prep: `pipeline/tts.py`(일레븐랩스 통파일 1회 호출 + 문장 시각, 말발굽 효과음 1회 생성) → `pipeline/plan.py`(문장 시각 → 장면 프레임 수 → 서버 토막 목록)
3. render: 서버 최대 20대가 토막(기본 30프레임)씩 Cycles 렌더
4. assemble: `pipeline/assemble.py` — 조각 이어 붙이기 + ASS 자막(Pretendard Black, 위 제목 띠·날짜 태그·숫자 카운터·펀치·구독 카드) + 소리(나레이션 기준 배경음악 -24dB · 바람 -32 · 말발굽 -25 · 포성 -24 · 스윕 -28, 마지막 -15 LUFS) → Releases
- ★ **위 제목 크기는 고정하지 말 것** (2026-12-10 사용자 지시 "글자 수가 달라지면 알아서 크기 맞춰서, 눈에 잘 띄게, 앞으로 쇼츠는 그렇게"): `assemble.py`가 Pretendard Black 실제 글자 폭을 재서 줄마다 화면 폭 980px에 꽉 차게 자동 크기(80~150, 줄끼리 1.3배 차이까지). 최소 90으로도 넘치면 글자를 2줄에 고르게 다시 나누고, 그래도 넘치면 3줄. 어두운 띠·날짜 태그 위치도 제목 크기에 맞춰 내려감. 제목은 줄당 8~13자가 가장 크게 보임
- ★ **자막 기준** (2026-12-10 사용자 지시 "앞으로 영상에도 이렇게" — `pipeline/subs.py`)
  1. 글자는 대본 `t`(숫자는 숫자) 그대로 — 성우가 읽은 내용과 같게, 요약·생략 금지. 받아쓰기(STT) 결과는 시각에만 쓰고 글자로 쓰지 않음(동음이의어·고유명사 오류 방지)
  2. 의미 단위로 끊기(kiwipiepy): 연결어미·조사·문장부호 뒤에서 끊고, 꾸밈말(~ㄴ/는/을)·'의'·한 글자 낱말·보조 용언·조사 없는 명사+명사("미국 해병대")·짧은 꾸밈 동사("계급장을 단")는 붙여 둠. 블록 공백 포함 12~16자 1줄, 길어도 2줄. 자막 글자 크기도 화면 폭(960px)에 맞춰 자동(최대 96)
  3. 싱크: 블록 시작·끝 = 첫·마지막 낱말의 실제 발화 시작·끝. 0.5초 안으로 이어지면 다음 블록 직전까지 붙이고 겹침 없음
  - 발화 시각 출처: 새 편은 일레븐랩스 글자별 시각(`alignment.json`, tts.py가 쉼 줄이기까지 반영해 저장), 없으면 Actions에서 faster-whisper 단어 시각을 대본 글자에 맞대어 사용(로그에 일치율)
- 렌더는 끝났는데 합치기만 실패하면 입력 `from_run`에 그 실행 번호를 넣어 다시 돌림 (프레임 재사용)
- ⚠️ **모든 장면에서 말의 앞모습이 보이게** (2026-12-09 사용자 지시 — 뒷모습은 이탈): 달리는 말은 +Y로, 카메라는 말 앞(+Y)에. 서 있는 말은 z 180도 돌려 카메라 쪽을 보게
- 말 모델에 서 있는 자세가 없음 → 서 있는 장면은 달리기 13프레임 자세(`pose_frame=13`)를 굳히고 문·모래주머니로 다리를 가림

## 2편 메러디스 빅토리호 (`ep02-meredith`, 장면 `blender/shots_ep02.py`)
- 계획표 2편 오노다는 사람 3D 모델이 필요해 무료 모델로 품질이 안 나와 뒤로 미룸 → 2편은 흥남 철수 메러디스 빅토리호(배·바다·피란민은 블렌더 기본 기능)
- `lib.victory_ship()`(139×19m, 뱃머리 +Y, 갑판 피란민·작업등) · `lib.ocean()`(오션 모디파이어, 시간=프레임/30) · `lib.crowd_on()`(털 파티클+사람 4종 인스턴스, rotation_mode NONE이라야 똑바로 섬) · `lib.snow()`(점 묶음 2개를 아래로 흘려 반복, 결정론) · `lib.sea_mine()` · `lib.searchlight()` · `lib.bundle()`
- 배 장면도 뱃머리가 카메라 쪽 (앞모습 규칙)
- 대본 `ambience`(바탕 소리)·`sfx_gen`(일레븐랩스 효과음 1회 생성) 지원

## 쇼츠 썸네일 (세로 1080×1920)
- 배경: `blender/shots.py`의 `thumb` 장면(편마다 핵심 장면, 말 얼굴 정면·크게)을 세션이나 Actions에서 `--still` 한 장 렌더
- 글자: `python pipeline/thumb.py <배경> <출력> "<태그 a | b>" "<1줄>" "<2줄>" [yellow|red|black]` — `[빨강]` `{노랑}`, 글자 크기는 실제 폭을 재서 줄마다 꽉 차게(고정 금지), 배경을 200px 내려 글자와 말 얼굴이 겹치지 않게, 주황 불빛·위쪽 어둡게·비네트 자동
- 시안은 서로 다른 문구 공식으로 2개 이상(A/B) → `thumbnails/<ep>_A.jpg` …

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
