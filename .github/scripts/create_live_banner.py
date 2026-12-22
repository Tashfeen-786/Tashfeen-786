#!/usr/bin/env python3
"""Render the existing profile banner as a gentle, looping cinematic GIF."""
from __future__ import annotations

import argparse
import io
import math
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageSequence

WIDTH, HEIGHT = 3200, 872
FRAME_COUNT = 24
FRAME_DURATION_MS = 150


def glow_layer() -> Image.Image:
    return Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))


def render_base(svg_path: Path) -> Image.Image:
    png_bytes = cairosvg.svg2png(
        url=str(svg_path),
        output_width=WIDTH,
        output_height=HEIGHT,
    )
    return Image.open(io.BytesIO(png_bytes)).convert("RGB")


def make_frame(base: Image.Image, index: int) -> Image.Image:
    phase = 2 * math.pi * index / FRAME_COUNT
    sx, sy = WIDTH / 1600, HEIGHT / 436
    canvas = base.convert("RGBA")

    # A gentle breathing reflection beneath the glass data cube.
    pulse = 0.5 + 0.5 * math.sin(phase)
    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    cx, cy = 1325 * sx, 294 * sy
    rx = (62 + 8 * pulse) * sx
    ry = (14 + 3 * pulse) * sy
    draw.ellipse(
        (cx - rx, cy - ry, cx + rx, cy + ry),
        fill=(255, 166, 108, int(17 + 14 * pulse)),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(8 * sx))
    canvas = Image.alpha_composite(canvas, layer)

    # A small cyan-copper glint travels slowly around the cube's existing orbit.
    angle = phase - math.pi / 2
    rotation = -math.radians(10)
    orbit_x = 1335 + 287 * math.cos(angle)
    orbit_y = 236 + 112 * math.sin(angle)
    glint_x = 1335 + (orbit_x - 1335) * math.cos(rotation) - (orbit_y - 236) * math.sin(rotation)
    glint_y = 236 + (orbit_x - 1335) * math.sin(rotation) + (orbit_y - 236) * math.cos(rotation)

    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    tail_points = []
    for step in range(8):
        trail_angle = angle - step * 0.035
        px = 1335 + 287 * math.cos(trail_angle)
        py = 236 + 112 * math.sin(trail_angle)
        px_rot = 1335 + (px - 1335) * math.cos(rotation) - (py - 236) * math.sin(rotation)
        py_rot = 236 + (px - 1335) * math.sin(rotation) + (py - 236) * math.cos(rotation)
        tail_points.append((px_rot * sx, py_rot * sy))
    draw.line(tail_points, fill=(57, 217, 220, 105), width=max(1, round(2 * sx)))
    draw.ellipse(
        (glint_x * sx - 2.8, glint_y * sy - 2.8, glint_x * sx + 2.8, glint_y * sy + 2.8),
        fill=(77, 232, 227, 235),
    )
    draw.ellipse(
        (glint_x * sx - 1, glint_y * sy - 1, glint_x * sx + 1, glint_y * sy + 1),
        fill=(248, 179, 121, 250),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(1.8 * sx))
    canvas = Image.alpha_composite(canvas, layer)

    # A restrained diagonal sheen moves over the cube only; typography stays still.
    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    sweep_x = (1160 + 360 * (index / (FRAME_COUNT - 1))) * sx
    draw.polygon(
        [
            (sweep_x - 12 * sx, 70 * sy),
            (sweep_x + 18 * sx, 70 * sy),
            (sweep_x + 82 * sx, 322 * sy),
            (sweep_x + 52 * sx, 322 * sy),
        ],
        fill=(80, 222, 228, 18),
    )
    mask = Image.new("L", (WIDTH, HEIGHT), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.polygon(
        [
            (1325 * sx, 70 * sy),
            (1453 * sx, 130 * sy),
            (1453 * sx, 261 * sy),
            (1325 * sx, 322 * sy),
            (1197 * sx, 261 * sy),
            (1197 * sx, 130 * sy),
        ],
        fill=255,
    )
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    layer = layer.filter(ImageFilter.GaussianBlur(5 * sx))
    canvas = Image.alpha_composite(canvas, layer)

    # A quiet moving glimmer runs along the lower circuitry.
    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    glimmer_x = (80 + 1440 * index / FRAME_COUNT) * sx
    glimmer_y = (382 - 27 * math.sin(phase)) * sy
    draw.ellipse(
        (
            glimmer_x - 13 * sx,
            glimmer_y - 2 * sy,
            glimmer_x + 13 * sx,
            glimmer_y + 2 * sy,
        ),
        fill=(52, 214, 221, 92),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(4 * sx))
    canvas = Image.alpha_composite(canvas, layer)

    return canvas.convert("RGB")


def create_gif(input_path: Path, output_path: Path) -> None:
    if not input_path.is_file():
        raise FileNotFoundError(f"Banner SVG not found: {input_path}")

    base = render_base(input_path)
    frames = [make_frame(base, frame_index) for frame_index in range(FRAME_COUNT)]

    # One shared palette prevents color flicker between frames.
    palette = frames[0].quantize(colors=96, method=Image.Quantize.MEDIANCUT)
    indexed_frames = [
        frame.quantize(palette=palette, dither=Image.Dither.NONE)
        for frame in frames
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    indexed_frames[0].save(
        output_path,
        save_all=True,
        append_images=indexed_frames[1:],
        duration=FRAME_DURATION_MS,
        loop=0,
        optimize=True,
        disposal=1,
    )

    with Image.open(output_path) as check:
        if check.n_frames != FRAME_COUNT:
            raise RuntimeError(f"Expected {FRAME_COUNT} frames, got {check.n_frames}")
        print(
            f"Created {output_path}: {check.width}x{check.height}, "
            f"{check.n_frames} frames, {output_path.stat().st_size} bytes"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    create_gif(args.input, args.output)


if __name__ == "__main__":
    main()
