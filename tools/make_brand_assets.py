#!/usr/bin/env python3
"""Generate placeholder brand images for the Oras Faucet integration.

Home Assistant 2026.3+ serves brand images from a ``brand/`` folder inside a
custom integration::

    custom_components/oras_faucet/brand/
        icon.png          256x256
        icon@2x.png       512x512
        logo.png          landscape, shortest side 256
        logo@2x.png       landscape, shortest side 512
        dark_icon.png     white mark for dark backgrounds
        dark_logo.png
        dark_icon@2x.png
        dark_logo@2x.png

The generated images are deliberately simple placeholders. Replace them with
the official Oras artwork (same file names and sizes) before publishing.

Usage::

    python tools/make_brand_assets.py
    python tools/make_brand_assets.py --brand-colour "#003B5C" --text ORAS
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BRAND_DIR = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "oras_faucet"
    / "brand"
)

SUPERSAMPLE = 4


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a bold sans-serif font, falling back to Pillow's default."""
    candidates = [
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


def _droplet(size: int, colour: tuple[int, int, int, int]) -> Image.Image:
    """Render a teardrop/droplet mark at ``size`` pixels."""
    big = size * SUPERSAMPLE
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    radius = int(big * 0.30)
    cx = big // 2
    cy = int(big * 0.62)

    # Round bottom.
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius], fill=colour
    )
    # Tapered top: union of the circle and a triangle gives the teardrop.
    apex = (cx, int(big * 0.06))
    left = (cx - radius, cy)
    right = (cx + radius, cy)
    draw.polygon([apex, left, right], fill=colour)

    # Cover the seam so the join is smooth.
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius], fill=colour
    )
    return image.resize((size, size), Image.LANCZOS)


def _rounded_icon(
    size: int, background: tuple[int, int, int, int], mark: tuple[int, int, int, int]
) -> Image.Image:
    """Icon: rounded square background with a centred droplet."""
    big = size * SUPERSAMPLE
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [0, 0, big - 1, big - 1], radius=int(big * 0.22), fill=background
    )
    canvas = canvas.resize((size, size), Image.LANCZOS)

    mark_size = int(size * 0.58)
    droplet = _droplet(mark_size, mark)
    canvas.alpha_composite(
        droplet, ((size - mark_size) // 2, (size - mark_size) // 2)
    )
    return canvas


def _logo(
    width: int,
    height: int,
    mark: tuple[int, int, int, int],
    text_colour: tuple[int, int, int, int],
    text: str,
) -> Image.Image:
    """Landscape logo: droplet mark followed by the brand text."""
    big_w, big_h = width * SUPERSAMPLE, height * SUPERSAMPLE
    canvas = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))

    mark_size = int(big_h * 0.62)
    droplet = _droplet(mark_size, mark)

    font = _load_font(int(big_h * 0.52))
    draw = ImageDraw.Draw(canvas)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    text_w = right - left
    text_h = bottom - top

    gap = int(big_w * 0.04)
    group_w = mark_size + gap + text_w
    start_x = (big_w - group_w) // 2

    canvas.alpha_composite(
        droplet, (start_x, (big_h - mark_size) // 2)
    )
    draw.text(
        (
            start_x + mark_size + gap - left,
            (big_h - text_h) // 2 - top,
        ),
        text,
        font=font,
        fill=text_colour,
    )
    return canvas.resize((width, height), Image.LANCZOS)


def _save(image: Image.Image, name: str) -> None:
    """Write one PNG into the integration's brand folder."""
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    path = BRAND_DIR / name
    image.save(path, "PNG", optimize=True)
    print(f"wrote {path.relative_to(BRAND_DIR.parents[2])} ({image.width}x{image.height})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brand-colour", default="#003B5C")
    parser.add_argument("--text", default="ORAS")
    args = parser.parse_args()

    rgb = tuple(int(args.brand_colour.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    brand = (*rgb, 255)
    white = (255, 255, 255, 255)

    _save(_rounded_icon(256, brand, white), "icon.png")
    _save(_rounded_icon(512, brand, white), "icon@2x.png")
    _save(_rounded_icon(256, (0, 0, 0, 0), white), "dark_icon.png")
    _save(_rounded_icon(512, (0, 0, 0, 0), white), "dark_icon@2x.png")

    _save(_logo(640, 256, brand, brand, args.text), "logo.png")
    _save(_logo(1280, 512, brand, brand, args.text), "logo@2x.png")
    _save(_logo(640, 256, white, white, args.text), "dark_logo.png")
    _save(_logo(1280, 512, white, white, args.text), "dark_logo@2x.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
