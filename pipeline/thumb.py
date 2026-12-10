"""쇼츠 썸네일(세로 1080×1920) — 3D 렌더 배경 + 태그 + 큰 글자 2줄.

사용법: python pipeline/thumb.py <배경 png> <출력 jpg> "<태그>" "<1줄>" "<2줄>" [tagStyle]
글자 강조: [빨강] {노랑}. 글자 크기는 고정하지 않고 실제 글자 폭을 재서 줄마다 화면 폭에 꽉 차게.
글자는 화면 위쪽~가운데(유튜브 쇼츠 버튼·제목에 안 가리는 곳)에 둔다.
"""
import os
import re
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "assets", "fonts", "Pretendard-Black.otf")
W, H = 1080, 1920
RED, YEL, WHITE = (255, 43, 43), (255, 216, 0), (255, 255, 255)


def segs(s):
    out = []
    for m in re.finditer(r"\[(.+?)\]|\{(.+?)\}|([^\[\{]+)", s):
        if m.group(1):
            out.append((m.group(1), RED))
        elif m.group(2):
            out.append((m.group(2), YEL))
        else:
            out.append((m.group(3), WHITE))
    return out


def fit(text, width, hi=230, lo=90):
    size = hi
    while size > lo and ImageFont.truetype(FONT, size).getlength(text) > width:
        size -= 2
    return size


def grade(bg, shift=200):
    """shift: 배경을 아래로 내려 위쪽 글자와 말 얼굴이 겹치지 않게 (위 빈 곳은 위쪽 하늘을 늘려 채움)"""
    bg = bg.convert("RGB").resize((W, H), Image.LANCZOS)
    if shift:
        top = bg.crop((0, 0, W, 40)).resize((W, shift + 40))
        nb = Image.new("RGB", (W, H))
        nb.paste(top, (0, 0))
        nb.paste(bg.crop((0, 0, W, H - shift)), (0, shift))
        bg = nb
    bg = ImageEnhance.Contrast(bg).enhance(1.3)
    bg = ImageEnhance.Color(bg).enhance(1.25)
    # 말 뒤쪽 주황 불빛 + 위쪽은 글자 읽히게 어둡게 + 가장자리 비네트
    glow = Image.new("RGB", (W, H), (255, 120, 30))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse((W * 0.05, H * 0.42, W * 0.95, H * 0.78), fill=120)
    mask = mask.filter(ImageFilter.GaussianBlur(160))
    bg = Image.composite(glow, bg, mask)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    m2 = Image.linear_gradient("L").resize((W, H))  # 위 0 → 아래 255
    m2 = m2.point(lambda v: int(max(0, 200 - v * 1.6)))  # 위쪽만 어둡게
    bg = Image.composite(dark, bg, m2)
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).rectangle((0, 0, W, H), fill=150)
    ImageDraw.Draw(vig).ellipse((-W * 0.2, -H * 0.05, W * 1.2, H * 1.05), fill=0)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    return Image.composite(dark, bg, vig)


def draw_line(img, y, text, size):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, size)
    plain = "".join(t for t, _ in segs(text))
    x = (W - f.getlength(plain)) / 2
    sw = max(8, int(size * 0.09))
    # 그림자
    sh = Image.new("L", (W, H), 0)
    ds = ImageDraw.Draw(sh)
    xx = x
    for t, _ in segs(text):
        ds.text((xx + 6, y + 10), t, font=f, fill=200, stroke_width=sw)
        xx += f.getlength(t)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(10)))
    for t, col in segs(text):
        d.text((x, y), t, font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0))
        x += f.getlength(t)
    return f.getbbox("가")[3]


def tag(img, text, y, style="yellow"):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 54)
    parts = [p.strip() for p in text.split("|")]
    bgc, fg = {"yellow": ((255, 216, 0), (15, 15, 15)), "red": ((220, 30, 30), (255, 255, 255)),
               "black": ((10, 10, 10), (255, 255, 255))}[style]
    pad, gap = 28, 34
    widths = [f.getlength(p) for p in parts]
    tw = sum(widths) + gap * (len(parts) - 1) + pad * 2
    x0 = (W - tw) / 2
    d.rounded_rectangle((x0, y, x0 + tw, y + 92), radius=12, fill=bgc)
    x = x0 + pad
    for k, p in enumerate(parts):
        d.text((x, y + 14), p, font=f, fill=fg)
        x += widths[k]
        if k < len(parts) - 1:
            d.line((x + gap / 2, y + 22, x + gap / 2, y + 70), fill=fg, width=4)
            x += gap


def main(bg_path, out, tag_text, l1, l2, style="yellow"):
    img = grade(Image.open(bg_path))
    sizes = [fit("".join(t for t, _ in segs(l)), 990) for l in (l1, l2)]
    lo = min(sizes)
    sizes = [min(s, int(lo * 1.3)) for s in sizes]
    tag(img, tag_text, 190, style)
    y = 320
    for l, s in zip((l1, l2), sizes):
        h = draw_line(img, y, l, s)
        y += int(s * 1.12)
    img.save(out, quality=93)
    print("썸네일", out, sizes)


if __name__ == "__main__":
    main(*sys.argv[1:])
