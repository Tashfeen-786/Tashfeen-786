#!/usr/bin/env python3
"""Add a cinematic motion treatment to the live contribution animation."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageSequence

WIDTH, HEIGHT = 960, 270
FRAME_COUNT = 30
FRAME_MS = 90


def lerp(a: int, b: int, t: float) -> int:
    return round(a + (b - a) * t)


def make_background() -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    for y in range(HEIGHT):
        t = y / max(1, HEIGHT - 1)
        draw.line(
            (0, y, WIDTH, y),
            fill=(lerp(7, 12, t), lerp(16, 29, t), lerp(31, 48, t)),
        )
    for x in range(34, WIDTH, 58):
        draw.line((x, 24, x, HEIGHT - 24), fill=(13, 43, 57), width=1)
    for y in (34, 62, 208, 236):
        draw.line((24, y, WIDTH - 24, y), fill=(13, 43, 57), width=1)
    for i in range(17):
        x = (i * 67 + 38) % (WIDTH - 70) + 35
        y = 29 if i % 2 == 0 else HEIGHT - 29
        draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(35, 104, 119))
    panel = (38, 56, WIDTH - 38, HEIGHT - 56)
    draw.rounded_rectangle(panel, radius=18, fill=(8, 21, 36), outline=(22, 77, 91), width=2)
    draw.line((58, 58, WIDTH - 58, 58), fill=(23, 76, 87), width=1)
    draw.line((58, HEIGHT - 58, WIDTH - 58, HEIGHT - 58), fill=(23, 76, 87), width=1)
    return image


def fit_frame(frame: Image.Image) -> Image.Image:
    frame = frame.convert("RGBA")
    frame.thumbnail((842, 132), Image.Resampling.LANCZOS)
    return frame


def add_sweep(canvas: Image.Image, phase: float) -> Image.Image:
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)
    center = int(-140 + (WIDTH + 280) * phase)
    for offset in range(-55, 56, 3):
        strength = max(0.0, 1.0 - abs(offset) / 58.0)
        alpha = int(18 * strength)
        if alpha:
            color = (42, 210, 218, alpha) if offset < 18 else (214, 147, 95, alpha // 2)
            x = center + offset
            draw.line((x, 60, x + 36, HEIGHT - 60), fill=color, width=2)
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    return Image.alpha_composite(canvas.convert("RGBA"), glow)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    source = Image.open(args.input)
    source_frames = [fit_frame(frame.copy()) for frame in ImageSequence.Iterator(source)]
    if not source_frames:
        raise SystemExit("Input contribution animation contains no frames")

    background = make_background()
    output_frames = []
    for index in range(FRAME_COUNT):
        phase = index / FRAME_COUNT
        position = phase * len(source_frames)
        current = int(position) % len(source_frames)
        following = (current + 1) % len(source_frames)
        fraction = position - int(position)
        live_frame = Image.blend(source_frames[current], source_frames[following], fraction)

        x = (WIDTH - live_frame.width) // 2
        y = (HEIGHT - live_frame.height) // 2

        halo = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        halo_draw = ImageDraw.Draw(halo)
        halo_draw.rounded_rectangle(
            (x - 10, y - 8, x + live_frame.width + 10, y + live_frame.height + 8),
            radius=12,
            fill=(20, 184, 190, 26),
        )
        halo = halo.filter(ImageFilter.GaussianBlur(18))
        composed = Image.alpha_composite(background.convert("RGBA"), halo)
        composed.alpha_composite(live_frame, (x, y))
        composed = add_sweep(composed, phase)

        node_x = int(75 + (WIDTH - 150) * phase)
        node_y = HEIGHT - 43 + int(4 * math.sin(phase * math.tau))
        node = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        node_draw = ImageDraw.Draw(node)
        node_draw.ellipse((node_x - 7, node_y - 7, node_x + 7, node_y + 7), fill=(53, 214, 203, 110))
        node_draw.ellipse((node_x - 2, node_y - 2, node_x + 2, node_y + 2), fill=(229, 167, 111, 220))
        node = node.filter(ImageFilter.GaussianBlur(4))
        composed = Image.alpha_composite(composed, node)
        output_frames.append(composed.convert("RGB"))

    palette = output_frames[0].convert("P", palette=Image.Palette.ADAPTIVE, colors=128)
    indexed = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in output_frames]
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    indexed[0].save(
        args.output,
        save_all=True,
        append_images=indexed[1:],
        duration=FRAME_MS,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"Created {args.output} with {len(indexed)} frames at {WIDTH}x{HEIGHT}")


if __name__ == "__main__":
    main()
