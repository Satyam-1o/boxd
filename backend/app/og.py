"""Server-side Open Graph image rendering for shared Wrapped cards.

Decodes the same compact base64url payload the frontend puts in share links and
draws a 1200x630 PNG with Pillow (no headless browser required).
"""

from __future__ import annotations

import base64
import io
import json
import os

import httpx
from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
BG = (10, 10, 10)
FG = (230, 230, 230)
MUTED = (138, 138, 138)
FAINT = (95, 95, 95)
ACCENT = (74, 157, 255)
BORDER = (30, 30, 30)

_FONT_CANDIDATES = {
    "regular": [
        "/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ],
    "bold": [
        "/usr/share/fonts/noto/NotoSansMono-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
    ],
    "black": [
        "/usr/share/fonts/noto/NotoSansMono-Black.ttf",
        "/usr/share/fonts/noto/NotoSansMono-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
    ],
}


def _font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES.get(weight, []):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def decode_wrapped(code: str) -> dict | None:
    if not code:
        return None
    try:
        padded = code.replace("-", "+").replace("_", "/")
        padded += "=" * ((4 - len(padded) % 4) % 4)
        data = json.loads(base64.b64decode(padded))
        if not isinstance(data, dict) or not data.get("u"):
            return None
        return data
    except Exception:
        return None


def _fit(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


async def _fetch_posters(urls: list[str], size: tuple[int, int]) -> list[Image.Image | None]:
    out: list[Image.Image | None] = []
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for url in urls:
            img = None
            if url:
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                        img = img.resize(size)
                except Exception:
                    img = None
            out.append(img)
    return out


def _compose(view: dict | None, posters: list[Image.Image | None]) -> bytes:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    pad = 64

    f_brand = _font("bold", 32)
    f_blk = _font("regular", 16)
    f_name = _font("bold", 46)
    f_meta = _font("regular", 21)
    f_big = _font("black", 100)
    f_label = _font("regular", 22)
    f_stat = _font("bold", 30)
    f_stat_label = _font("regular", 13)
    f_small = _font("regular", 15)

    d.text((pad, 46), "boxd.", font=f_brand, fill=FG)
    d.text((W - pad - 70, 52), "WRAPPED", font=f_blk, fill=FAINT)

    if view is None:
        d.text((pad, 210), "Your film year,", font=f_name, fill=FG)
        d.text((pad, 262), "wrapped.", font=f_name, fill=FG)
        d.text(
            (pad, 340),
            "letterboxd stats + recommendations, in one shareable card.",
            font=f_label,
            fill=MUTED,
        )
    else:
        name = str(view.get("n") or view.get("u") or "")
        meta = f"@{view.get('u')}"
        if view.get("m"):
            meta += f" · since {view['m']}"
        d.text((pad, 104), _fit(d, name, f_name, W - 2 * pad), font=f_name, fill=FG)
        d.text((pad, 160), _fit(d, meta, f_meta, W - 2 * pad), font=f_meta, fill=MUTED)

        films = view.get("f") or 0
        d.text((pad, 196), f"{films:,}", font=f_big, fill=FG)
        d.text((pad, 320), "films watched", font=f_label, fill=MUTED)

        # stat strip
        stats = [
            ("avg rating", f"{view['r']}" if view.get("r") is not None else "—"),
            ("hours", f"{round(view['h']):,}" if view.get("h") is not None else "—"),
            ("liked", f"{view['l']:,}" if view.get("l") is not None else "—"),
            ("streak", f"{view['s']}d" if view.get("s") else "—"),
        ]
        x = pad
        for label, value in stats:
            d.text((x, 364), value, font=f_stat, fill=FG)
            d.text((x, 402), label, font=f_stat_label, fill=FAINT)
            x += 150

        # posters
        thumb_w, thumb_h, gap = 96, 144, 14
        total = len(posters) * thumb_w + max(0, len(posters) - 1) * gap
        px = (W - total) // 2
        py = 430
        for p in posters:
            if p is not None:
                mask = Image.new("L", (thumb_w, thumb_h), 0)
                ImageDraw.Draw(mask).rounded_rectangle([0, 0, thumb_w, thumb_h], radius=6, fill=255)
                img.paste(p, (px, py), mask)
            else:
                d.rounded_rectangle([px, py, px + thumb_w, py + thumb_h], radius=6, outline=BORDER, width=1)
            d.rounded_rectangle(
                [px, py, px + thumb_w, py + thumb_h], radius=6, outline=BORDER, width=1
            )
            px += thumb_w + gap

    # footer
    d.line([(pad, H - 46), (W - pad, H - 46)], fill=BORDER, width=1)
    d.text((pad, H - 34), "made with boxd", font=f_small, fill=FAINT)
    if view is not None:
        right = f"{view.get('t', 0):,} films in {view.get('y', '')}"
        d.text((W - pad - draw_width(d, right, f_small), H - 34), right, font=f_small, fill=FAINT)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def draw_width(d: ImageDraw.ImageDraw, text: str, font) -> int:
    return int(d.textlength(text, font=font))


async def render_wrapped_og(code: str) -> bytes:
    view = decode_wrapped(code)
    posters: list[Image.Image | None] = []
    if view is not None:
        urls = []
        for pair in (view.get("p") or [])[:4]:
            urls.append(pair[0] if pair and pair[0] else "")
        if urls:
            posters = await _fetch_posters(urls, (96, 144))
    return _compose(view, posters)