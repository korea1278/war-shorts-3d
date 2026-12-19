"""쇼츠 자막 만들기 — 실제 오디오의 발화 시각에 맞추고, 한국어 의미 단위로 끊는다.

(2026-12-10 사용자 지시) 기준
1. 글자는 대본(`t`, 숫자는 숫자로)을 그대로 쓴다 — 성우가 읽은 내용과 같고, 요약·생략 없음.
   받아쓰기(STT) 결과는 시각을 재는 데만 쓰고 글자로는 쓰지 않는다(동음이의어·고유명사 오류 방지).
2. 의미 단위로 끊기: 형태소 분석(kiwipiepy)으로 연결어미·조사·문장부호 뒤에서 끊고,
   관형사·관형형(~ㄴ/는/을)·'의'·한 글자 낱말·보조 용언(사 주다) 앞뒤는 끊지 않는다.
   한 블록 공백 포함 12~18자(1줄) — 어절(띄어쓰기) 단위로만 끊고 낱말 중간은 절대 안 끊음(2026-12-15).
   18자를 넘으면 어절째 다음 자막으로, 쉼표·문장 부호 자리에서 먼저 끊고, 날짜·숫자+단위는 한 자막에.
   화면 자막·SRT에서 마침표·쉼표는 빼고 물음표·느낌표만 남김(대본·TTS에는 그대로).
3. 싱크: 블록 시작 = 첫 낱말의 발화 시작, 끝 = 마지막 낱말의 발화 끝.
   다음 블록과 0.5초 안으로 이어지면 끊기지 않게 다음 시작 직전까지 붙이고, 겹치지 않게 한다.

발화 시각 출처 (먼저 있는 것)
  a) episodes/<ep>/alignment.json — 일레븐랩스가 준 글자별 시각(쉼 줄이기 반영). 새 편은 tts.py가 자동 저장
  b) faster-whisper 단어 시각 (Actions) — 대본 글자와 맞대어 시각만 가져옴
"""
import difflib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_C, GOOD_LO, GOOD_HI, MAX_C = 6, 12, 18, 18  # 2026-12-15: 한 자막 공백 포함 12~18자, 18자 넘으면 어절째 다음 자막으로
SHORT = (4, 6, 10, 10)  # 2026-12-18 짧은 자막(참고 영상식, 낱말 1~2개) — 대본 "sub_len": "short"이면 이것으로


def norm(s):
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s)


# ---------- 1) 대본 글자별 발화 시각 ----------
def char_times_from_alignment(ep_dir, says):
    al = json.load(open(os.path.join(ep_dir, "alignment.json"), encoding="utf-8"))
    chars, st, en = al["chars"], al["starts"], al["ends"]
    joined = "".join(chars)
    out, pos = [], 0
    for say in says:
        k = joined.find(say[:6], pos)
        k = pos if k < 0 else k
        out.append([(st[k + i], en[k + i]) if k + i < len(chars) else None for i in range(len(say))])
        pos = k + len(say)
    return out


def char_times_from_whisper(audio, says):
    from faster_whisper import WhisperModel
    model = None
    for name in ("large-v3-turbo", "turbo", "small"):
        try:
            model = WhisperModel(name, device="cpu", compute_type="int8")
            print("받아쓰기 모델:", name, flush=True)
            break
        except Exception as e:  # noqa
            print("모델 실패", name, e, flush=True)
    segs, _ = model.transcribe(audio, language="ko", word_timestamps=True, vad_filter=False,
                               initial_prompt=" ".join(says)[:400], condition_on_previous_text=False)
    # 받아쓰기 글자 하나하나에 시각 붙이기 (낱말 시각을 글자 수로 나눔)
    a_chars, a_t = [], []
    asr_text = []
    for s in segs:
        for w in s.words:
            c = norm(w.word)
            asr_text.append(w.word)
            for i, ch in enumerate(c):
                a_chars.append(ch)
                d = (w.end - w.start) / max(1, len(c))
                a_t.append((w.start + d * i, w.start + d * (i + 1)))
    # 대본 글자(공백·문장부호 뺀 것)와 맞대기
    s_chars, s_idx = [], []
    for li, say in enumerate(says):
        for ci, ch in enumerate(say):
            if norm(ch):
                s_chars.append(ch)
                s_idx.append((li, ci))
    sm = difflib.SequenceMatcher(None, s_chars, a_chars, autojunk=False)
    m = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            m[blk.a + k] = a_t[blk.b + k]
    ratio = sm.ratio()
    print(f"대본 ↔ 받아쓰기 일치율 {ratio * 100:.1f}%", flush=True)
    print("받아쓰기:", "".join(asr_text)[:2000], flush=True)
    out = [[None] * len(say) for say in says]
    for k, (li, ci) in enumerate(s_idx):
        out[li][ci] = m.get(k)
    return out, ratio


def fill_gaps(times, line_spans):
    """시각이 없는 글자는 앞뒤 시각 사이로 채움"""
    for li, tl in enumerate(times):
        s0, e0 = line_spans[li]["start"], line_spans[li]["end"]
        known = [(i, t) for i, t in enumerate(tl) if t]
        if not known:
            n = len(tl)
            for i in range(n):
                tl[i] = (s0 + (e0 - s0) * i / n, s0 + (e0 - s0) * (i + 1) / n)
            continue
        for i in range(len(tl)):
            if tl[i]:
                continue
            prev = max([k for k in known if k[0] < i], default=None, key=lambda x: x[0])
            nxt = min([k for k in known if k[0] > i], default=None, key=lambda x: x[0])
            a = prev[1][1] if prev else s0
            b = nxt[1][0] if nxt else max(a, e0)
            tl[i] = (a, b)
    return times


# ---------- 2) 화면 글자(t) 낱말 ↔ 읽는 글자(say) 낱말 ----------
def word_spans(text):
    return [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]


def display_word_times(t, say, say_ct):
    sw, tw = word_spans(say), word_spans(t)
    s_words = [norm(say[a:b]) for a, b in sw]
    t_words = [norm(t[a:b]) for a, b in tw]
    s_tm = []
    for a, b in sw:
        ts = [say_ct[i] for i in range(a, b) if norm(say[i]) and say_ct[i]]
        ts = ts or [say_ct[a]]
        s_tm.append((min(x[0] for x in ts), max(x[1] for x in ts)))
    out = [None] * len(tw)
    sm = difflib.SequenceMatcher(None, s_words, t_words, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(j2 - j1):
                out[j1 + k] = s_tm[i1 + k]
        else:  # 숫자 표기 등 다른 덩어리 — 읽는 구간을 글자 수 비율로 나눔
            if i2 > i1:
                a, b = s_tm[i1][0], s_tm[i2 - 1][1]
            else:
                a = s_tm[i1 - 1][1] if i1 > 0 else s_tm[0][0]
                b = s_tm[i1][0] if i1 < len(s_tm) else a
            lens = [max(1, len(t_words[j])) for j in range(j1, j2)]
            tot, cur = sum(lens), a
            for k, L in enumerate(lens):
                nx = cur + (b - a) * L / tot
                out[j1 + k] = (cur, nx)
                cur = nx
    return [(t[a:b], out[i]) for i, (a, b) in enumerate(tw)]


# ---------- 3) 의미 단위로 끊기 ----------
_KIWI = None


def break_scores(text):
    """낱말 i 뒤에서 끊을 때 점수 (클수록 좋은 끊는 곳)"""
    global _KIWI
    from kiwipiepy import Kiwi
    if _KIWI is None:
        _KIWI = Kiwi()
    toks = _KIWI.tokenize(text)
    spans = word_spans(text)
    scores = []
    for wi, (a, b) in enumerate(spans):
        last = [t for t in toks if a <= t.start < b]
        nxt = [t for t in toks if wi + 1 < len(spans) and spans[wi + 1][0] <= t.start < spans[wi + 1][1]]
        tag = last[-1].tag if last else ""
        form = last[-1].form if last else ""
        sc = 0.0
        if tag in ("SF", "SE"):
            sc += 4
        elif tag == "SP" or text[b - 1:b] == ",":
            sc += 3.5
        elif tag == "EF":
            sc += 3.5
        elif tag == "EC":
            sc += 3 if form not in ("어", "아", "게", "지") else 0.5
        elif tag in ("JKS", "JX", "JKO"):
            sc += 1.6
        elif tag == "JKB":
            sc += 1.2
        elif tag == "JC":  # 'A와 B'·'칼과 활'은 한 덩어리 (2026-12-18)
            sc -= 3
        if tag in ("ETM", "MM", "JKG", "XPN") or tag.startswith("SN"):
            sc -= 4
        if len(norm(text[a:b])) <= 1:
            sc -= 3
        if nxt and nxt[0].tag in ("VX", "NNB", "XSN", "VCP"):
            sc -= 4
        # 다음 낱말이 짧은 꾸밈말(단·잃은 등 ~ㄴ/은/는/을)이면 앞 목적어와 붙여 둠 ("계급장을 단")
        if nxt and nxt[-1].tag == "ETM" and len(norm(text[spans[wi + 1][0]:spans[wi + 1][1]])) <= 2:
            sc -= 3.5
        # '실어 나를'처럼 -어/-아 뒤에 동사가 바로 오면 붙임 (10편 "실어 / 나를 수" 방지)
        if tag == "EC" and form in ("어", "아", "여", "어서", "아서") and nxt and nxt[0].tag.startswith("VV"):
            sc -= 4
        # 꾸밈 동사 하나만 남는 '전조등을 / 켠 택시'는 목적어와 붙임
        if nxt and len(nxt) >= 2 and nxt[0].tag.startswith("VV") and nxt[1].tag == "ETM" and tag == "JKO":
            sc -= 3
        # 다음 낱말이 짧은 연결 동사(당겨·적셔 ~)면 앞 목적어와 붙임 ("활을 당겨") (2026-12-18)
        if nxt and nxt[-1].tag == "EC" and len(norm(text[spans[wi + 1][0]:spans[wi + 1][1]])) <= 2:
            sc -= 3
        # 따옴표를 연 짧은 말은 닫힐 때까지 붙임 ("“절대 / 항복하지" 방지)
        if re.match(r"[“\"‘']", text[a:b]) and not re.search(r"[”\"’']$", text[a:b][1:]):
            sc -= 4
        # 숫자 덩어리는 끊지 않음 ("1만 4천 명", "12월 23일")
        cur_w, nxt_w = text[a:b], (text[spans[wi + 1][0]:spans[wi + 1][1]] if wi + 1 < len(spans) else "")
        if re.search(r"\d", cur_w) and (re.match(r"\d", nxt_w) or nxt_w in ("명", "명이", "명을", "개", "발", "번", "척")):
            sc -= 6
        # 이름 + 숫자 ("김치 1번"), 'A도 없이' 같은 짝 표현은 붙여 둠
        if re.match(r"\d", nxt_w) and tag in ("NNG", "NNP"):
            sc -= 4
        if nxt_w.startswith(("없이", "없는", "없었", "만큼", "뿐")):
            sc -= 4
        # 조사 없는 명사 + 명사는 한 덩어리 ("미국 해병대", "베가스 전초")
        if tag in ("NNP", "NNG") and nxt and nxt[0].tag in ("NNG", "NNP"):
            sc -= 3.5
        scores.append(sc)
    return scores


def chunk_line(words, text):
    """words: [(낱말, (시작,끝))] — 동적 계획법으로 12~16자 블록 + 좋은 끊는 곳"""
    n = len(words)
    sc = break_scores(text)

    def blen(i, j):
        return len(" ".join(w for w, _ in words[i:j]))

    def cost(i, j):
        L = blen(i, j)
        c = 0.0
        if L > MAX_C and j - i > 1 and MAX_C <= 10 and L <= MAX_C + 4 and all(sc[k] <= -3 for k in range(i, j - 1)):
            c += (L - MAX_C) * 3  # 짧은 자막: 날짜·'방독 두건'처럼 끊으면 안 되는 덩어리는 14자까지 허용 (2026-12-18)
        elif L > MAX_C and j - i > 1:
            c += 500 + (L - MAX_C) * 50  # 사실상 금지
        elif L > GOOD_HI:
            c += (L - GOOD_HI) * 2.5
        elif L < GOOD_LO:
            c += (GOOD_LO - L) * (0.6 if j == n else 1.2)
        if L < MIN_C and n > 1:
            c += 8 if (MAX_C > 10 or L < 3) else 2.5  # 짧은 자막: '그래도'·'손목에' 같은 3자 덩어리는 조금만 벌점
        if j < n:
            c -= sc[j - 1] * 2.2
        return c

    best = [0.0] + [1e9] * n
    back = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(max(0, j - 8), j):
            v = best[i] + cost(i, j)
            if v < best[j]:
                best[j], back[j] = v, i
    cuts, j = [], n
    while j > 0:
        cuts.append((back[j], j))
        j = back[j]
    return [words[i:j] for i, j in reversed(cuts)]


def two_lines(text):
    """16자를 넘는 블록(한 낱말이 길 때 등)은 2줄로"""
    if len(text) <= max(GOOD_HI, 14 if MAX_C <= 10 else 0) or " " not in text:
        return text
    sp = [m.start() for m in re.finditer(" ", text)]
    k = min(sp, key=lambda p: abs(p - len(text) / 2))
    return text[:k] + "\\N" + text[k + 1:]


# ---------- 전체 ----------
def build(ep, audio=None):
    ep_dir = os.path.join(ROOT, "episodes", ep)
    sc = json.load(open(os.path.join(ep_dir, "script.json"), encoding="utf-8"))
    tm = json.load(open(os.path.join(ep_dir, "timing.json")))
    global MIN_C, GOOD_LO, GOOD_HI, MAX_C
    if sc.get("sub_len") == "short":
        MIN_C, GOOD_LO, GOOD_HI, MAX_C = SHORT
    says = [l["say"].strip() for l in sc["lines"]]
    src, ratio = "alignment", None
    if os.path.exists(os.path.join(ep_dir, "alignment.json")):
        ct = char_times_from_alignment(ep_dir, says)
    else:
        src = "whisper"
        ct, ratio = char_times_from_whisper(audio or os.path.join(ep_dir, "audio", "narration.mp3"), says)
    ct = fill_gaps(ct, tm["lines"])
    blocks = []
    for li, l in enumerate(sc["lines"]):
        t = l.get("t", l["say"]).strip()
        words = display_word_times(t, says[li], ct[li])
        for grp in chunk_line(words, t):
            blocks.append({"line": li, "text": " ".join(w for w, _ in grp),
                           "start": grp[0][1][0], "end": grp[-1][1][1]})
    # 겹침 없애고 이어지게
    for k, b in enumerate(blocks):
        b["start"] = max(b["start"] - 0.05, blocks[k - 1]["end"] if k else 0.0)
        nxt = blocks[k + 1]["start"] - 0.05 if k + 1 < len(blocks) else None
        if nxt is not None and nxt - b["end"] < 0.5:
            b["end"] = nxt - 0.02
        else:
            b["end"] = b["end"] + 0.15 if nxt is None else min(b["end"] + 0.15, nxt - 0.02)
        b["end"] = max(b["end"], b["start"] + 0.35)
        # 자막 구두점: 마침표·쉼표 등은 빼고 물음표·느낌표만 남김 (2026-12-14·15 사용자 지시)
        # — 숫자 속 소수점(1.5)·천 단위 쉼표(100,000)는 그대로. 끊는 자리는 빼기 전에 쉼표·부호 위치로 이미 정해짐
        b["text"] = re.sub(r"(?<!\d)[.,;:]|[.,;:](?!\d)", "", b["text"])
        b["text"] = re.sub(r"\s+", " ", b["text"]).strip()
        b["text"] = two_lines(b["text"])
        b["start"], b["end"] = round(b["start"], 3), round(b["end"], 3)
    out = {"source": src, "match": ratio, "blocks": blocks}
    json.dump(out, open(os.path.join(ep_dir, "subs.json"), "w"), ensure_ascii=False, indent=1)
    for b in blocks:
        print(f'{b["start"]:6.2f}~{b["end"]:6.2f}  {len(b["text"].replace(chr(92) + "N", " ")):2d}자  {b["text"]}', flush=True)
    return out


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
