#!/usr/bin/env python3
"""Генерация assets/router.ico и assets/router.png (иконка роутера)."""

from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError as exc:
    raise SystemExit(
        "Установите Pillow: python -m pip install Pillow"
    ) from exc

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Xiaomi-style palette
BG = (21, 34, 56, 255)  # #152238
BODY = (255, 103, 0, 255)  # #FF6700
BODY_DARK = (232, 92, 0, 255)
LED = (255, 255, 255, 255)
LED_OFF = (180, 90, 40, 255)
ANTENNA = (240, 240, 245, 255)
WIFI = (255, 255, 255, 200)


def draw_router(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = size / 256.0

    # Фон — скруглённый квадрат
    pad = int(8 * m)
    d.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=int(36 * m),
        fill=BG,
    )

    cx = size // 2
    body_w = int(148 * m)
    body_h = int(72 * m)
    body_top = int(108 * m)
    body_left = cx - body_w // 2
    d.rounded_rectangle(
        (body_left, body_top, body_left + body_w, body_top + body_h),
        radius=int(14 * m),
        fill=BODY,
    )
    # Тень снизу корпуса
    d.rounded_rectangle(
        (
            body_left,
            body_top + int(8 * m),
            body_left + body_w,
            body_top + body_h,
        ),
        radius=int(14 * m),
        fill=BODY_DARK,
    )
    d.rounded_rectangle(
        (body_left, body_top, body_left + body_w, body_top + int(body_h * 0.72)),
        radius=int(14 * m),
        fill=BODY,
    )

    # Антенны
    ant_w = int(12 * m)
    ant_h = int(44 * m)
    ant_y = int(62 * m)
    for ax in (cx - int(52 * m), cx + int(52 * m)):
        d.rounded_rectangle(
            (ax - ant_w // 2, ant_y, ax + ant_w // 2, ant_y + ant_h),
            radius=int(6 * m),
            fill=ANTENNA,
        )
        d.ellipse(
            (
                ax - int(10 * m),
                ant_y - int(6 * m),
                ax + int(10 * m),
                ant_y + int(8 * m),
            ),
            fill=ANTENNA,
        )

    # Светодиоды
    led_y = body_top + int(28 * m)
    for i, lx in enumerate(range(body_left + int(28 * m), body_left + body_w, int(24 * m))):
        color = LED if i % 2 == 0 else LED_OFF
        d.ellipse(
            (lx, led_y, lx + int(10 * m), led_y + int(10 * m)),
            fill=color,
        )

    # Wi‑Fi дуги
    for r, w in ((int(22 * m), int(4 * m)), (int(34 * m), int(3 * m)), (int(46 * m), int(2 * m))):
        d.arc(
            (cx - r, body_top - r - int(8 * m), cx + r, body_top + r - int(8 * m)),
            start=200,
            end=340,
            fill=WIFI,
            width=w,
        )

    return img


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    master = draw_router(256)
    png_path = ASSETS / "router.png"
    master.save(png_path, "PNG")

    size_list = [256, 128, 64, 48, 32, 16]
    icons = [draw_router(s).convert("RGBA") for s in size_list]
    ico_path = ASSETS / "router.ico"
    base = icons[0].copy()
    base.save(
        ico_path,
        format="ICO",
        sizes=[(s, s) for s in size_list],
        append_images=icons[1:],
    )
    print(f"OK: {png_path}")
    print(f"OK: {ico_path}")


if __name__ == "__main__":
    main()
