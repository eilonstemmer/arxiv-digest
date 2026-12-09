"""Page images: PDF/image upload -> stored page JPEGs; per-viewer watermark at serve time."""
from __future__ import annotations

import io
import math
import pymupdf
from PIL import Image, ImageDraw, ImageFont

PAGE_WIDTH = 1200  # stored page width in px
COVER_WIDTH = 360


def jpeg(img: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def render_upload(data: bytes, filename: str) -> dict[str, bytes]:
    """Render an uploaded PDF (or single image) to {"1.jpg": ..., "n.jpg": ..., "cover.jpg": ...}."""
    # One page in memory at a time (only the JPEGs are kept), so long PDFs fit on a small server.
    out: dict[str, bytes] = {}

    def add(img: Image.Image) -> None:
        if img.width != PAGE_WIDTH:
            img = img.resize((PAGE_WIDTH, round(img.height * PAGE_WIDTH / img.width)))
        if not out:
            out["cover.jpg"] = cover_of(img)
        out[f"{len(out)}.jpg"] = jpeg(img, 82)

    if filename.lower().endswith(".pdf"):
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            for page in doc:
                zoom = PAGE_WIDTH / page.rect.width
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                add(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
                del pix
                pymupdf.TOOLS.store_shrink(100)  # drop MuPDF's page cache (else up to 256 MB)
    else:
        add(Image.open(io.BytesIO(data)).convert("RGB"))
    if not out:
        raise ValueError("empty file")
    return out


def cover_of(img: Image.Image) -> bytes:
    return jpeg(img.resize((COVER_WIDTH, round(img.height * COVER_WIDTH / img.width))), 80)


def watermarked(data: bytes, label: str) -> bytes:
    """Return the page as JPEG with the viewer's label tiled diagonally across it."""
    page = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = page.size
    font = ImageFont.load_default(size=max(18, w // 45))
    tile = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    step_y = max(120, h // 9)
    step_x = int(draw.textlength(label, font=font)) + 140
    for y in range(0, h * 2, step_y):
        offset = (y // step_y % 2) * step_x // 2
        for x in range(-step_x, w * 2, step_x):
            draw.text((x + offset, y), label, font=font, fill=(30, 40, 60, 34))
    tile = tile.rotate(math.degrees(math.atan2(h, w)) * 0.6, center=(w, h))
    tile = tile.crop((w // 2, h // 2, w // 2 + w, h // 2 + h))
    page.paste(tile, (0, 0), tile)
    # Solid footer line so a crop of the diagonal marks still leaves an ID.
    ImageDraw.Draw(page).text((20, h - 30), label, font=ImageFont.load_default(size=16), fill=(120, 120, 120))
    buf = io.BytesIO()
    page.save(buf, "JPEG", quality=80)
    return buf.getvalue()
