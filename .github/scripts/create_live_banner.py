#!/usr/bin/env python3
"""Render the existing profile banner as a gentle, looping cinematic GIF."""
from __future__ import annotations

import argparse
import io
import math
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageSequence

WIDTH, HEIGHT = 4800, 1308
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

    # Gentle globe illumination pulse.
    pulse = 0.5 + 0.5 * math.sin(phase)
    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    cx, cy = 1290 * sx, 199 * sy
    radius = (114 + 5 * pulse) * sx
    draw.ellipse(
        (cx-radius, cy-radius, cx+radius, cy+radius),
        outline=(70, 225, 237, int(28 + 18*pulse)),
        width=max(2, round(5*sx)),
    )
    draw.ellipse(
        (cx-radius*.82, cy-radius*.82, cx+radius*.82, cy+radius*.82),
        fill=(30, 170, 210, int(8 + 9*pulse)),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(10*sx))
    canvas = Image.alpha_composite(canvas, layer)

    # A luminous cyan/copper satellite moves slowly around the primary orbit.
    angle = phase - math.pi/2
    rotation = -math.radians(15)
    ox = 1290 + 270 * math.cos(angle)
    oy = 202 + 94 * math.sin(angle)
    gx = 1290 + (ox-1290)*math.cos(rotation) - (oy-202)*math.sin(rotation)
    gy = 202 + (ox-1290)*math.sin(rotation) + (oy-202)*math.cos(rotation)

    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    tail = []
    for step in range(12):
        a = angle - step*0.028
        px = 1290 + 270*math.cos(a)
        py = 202 + 94*math.sin(a)
        rx = 1290 + (px-1290)*math.cos(rotation) - (py-202)*math.sin(rotation)
        ry = 202 + (px-1290)*math.sin(rotation) + (py-202)*math.cos(rotation)
        tail.append((rx*sx, ry*sy))
    draw.line(tail, fill=(59, 219, 232, 130), width=max(2, round(2.2*sx)))
    draw.ellipse((gx*sx-5*sx, gy*sy-5*sy, gx*sx+5*sx, gy*sy+5*sy),
                 fill=(64, 234, 239, 240))
    draw.ellipse((gx*sx-1.8*sx, gy*sy-1.8*sy, gx*sx+1.8*sx, gy*sy+1.8*sy),
                 fill=(255, 190, 133, 255))
    layer = layer.filter(ImageFilter.GaussianBlur(2.2*sx))
    canvas = Image.alpha_composite(canvas, layer)

    # Slow moving gleam crosses the globe; all typography remains still.
    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    sweep_x = (1176 + 228*(index/(FRAME_COUNT-1))) * sx
    draw.polygon(
        [(sweep_x-12*sx, 88*sy), (sweep_x+12*sx, 88*sy),
         (sweep_x+54*sx, 310*sy), (sweep_x+29*sx, 310*sy)],
        fill=(92, 225, 244, 22),
    )
    mask = Image.new("L", (WIDTH, HEIGHT), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((1178*sx, 87*sy, 1402*sx, 311*sy), fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    layer = layer.filter(ImageFilter.GaussianBlur(6*sx))
    canvas = Image.alpha_composite(canvas, layer)

    # Slow glimmer travels along the bottom data track.
    layer = glow_layer()
    draw = ImageDraw.Draw(layer)
    glimmer_x = (90 + 1420*index/FRAME_COUNT)*sx
    glimmer_y = (388 - 8*math.sin(phase))*sy
    draw.ellipse((glimmer_x-16*sx, glimmer_y-3*sy,
                  glimmer_x+16*sx, glimmer_y+3*sy),
                 fill=(57, 214, 231, 105))
    layer = layer.filter(ImageFilter.GaussianBlur(5*sx))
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
