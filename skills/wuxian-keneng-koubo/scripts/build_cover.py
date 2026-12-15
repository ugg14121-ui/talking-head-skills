#!/usr/bin/env python3
"""Compose a 1080 × 1440 Douyin cover from a real still or video frame on macOS."""

import argparse
from itertools import cycle
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, UnidentifiedImageError


WIDTH, HEIGHT = 1080, 1440
SIZE = (WIDTH, HEIGHT)
FONTS = Path("/System/Library/Fonts")
CJK = FONTS / "STHeiti Medium.ttc"
LATIN = FONTS / "Supplemental/Arial Black.ttf"
DISPLAY = FONTS / "Supplemental/Impact.ttf"
LANCZOS = Image.Resampling.LANCZOS


def read_frame(source, at, temp):
    if at is None:
        with Image.open(source) as image:
            return ImageOps.exif_transpose(image).convert("RGB")
    path = temp / "frame.png"
    subprocess.run([
        "ffmpeg", "-v", "error", "-ss", str(at), "-i", str(source),
        "-map", "0:v:0", "-frames:v", "1", str(path),
    ], check=True)
    if not path.exists():
        raise ValueError("选帧时间超出视频范围。")
    with Image.open(path) as image:
        return image.convert("RGB")


def cutout(frame, temp):
    frame_path, mask_path = temp / "portrait.png", temp / "mask.png"
    frame.save(frame_path)
    helper = Path(__file__).with_name("cover_portrait.swift")
    result = subprocess.run(
        ["swift", str(helper), str(frame_path), str(mask_path)],
        text=True, stdout=subprocess.PIPE, check=True,
    )
    face_x, face_y, face_width, face_height = json.loads(result.stdout)
    scale = min(470 / (frame.height * face_height), 455 / (frame.width * face_width))
    scaled = (round(frame.width * scale), round(frame.height * scale))
    pos = (
        round(545 - (face_x + face_width / 2) * scaled[0]),
        round(741 - (face_y + face_height / 2) * scaled[1]),
    )
    portrait = frame.resize(scaled, LANCZOS)
    portrait = ImageEnhance.Color(portrait).enhance(1.05)
    portrait = portrait.filter(ImageFilter.UnsharpMask(radius=1.4, percent=25, threshold=4))
    with Image.open(mask_path) as image:
        mask = image.convert("L").resize(scaled, LANCZOS)
    mask = mask.point(lambda value: max(0, min(255, round((value - 24) * 255 / 207))))
    if not mask.getbbox():
        raise ValueError("未得到可用的人物蒙版，请换一帧。")
    portrait = portrait.convert("RGBA")
    portrait.putalpha(mask)
    return portrait, pos


def tint(mask, color):
    layer = Image.new("RGBA", mask.size, color)
    layer.putalpha(mask)
    return layer


def shift(mask, x, y):
    result = Image.new("L", SIZE)
    result.paste(mask, (x, y))
    return result


def backdrop(frame, x, y):
    light = np.exp(-((x - .83)**2 / .38 + (y - .29)**2 / .60))
    diagonal = np.clip(x * .86 + .13 - (y - .6) * .21, 0, 1)
    left, right = np.array([91, 42, 25]), np.array([230, 178, 117])
    pixels = left + (right - left) * diagonal[:, :, None]
    pixels += light[:, :, None] * np.array([15, 15, 12])
    pixels += np.random.default_rng(256).normal(0, .85, (HEIGHT, WIDTH, 1))
    base = Image.fromarray(np.uint8(np.clip(pixels, 0, 255))).convert("RGBA")
    source = ImageOps.fit(frame, SIZE, centering=(.5, .35)).filter(ImageFilter.GaussianBlur(40))
    warm = ImageOps.colorize(ImageOps.grayscale(source), "#612d19", "#ffdfac").convert("RGBA")
    base = Image.blend(base, warm, .29)
    panels = [
        ([(-50, -60), (610, -60), (1115, 330), (1115, 452)], (69, 35, 23, 33)),
        ([(775, 0), (1080, 0), (1080, 690), (672, 369)], (255, 223, 177, 28)),
        ([(0, 0), (259, 0), (765, 342), (690, 398), (0, 131)], (252, 209, 156, 21)),
    ]
    for polygon, color in panels:
        overlay = Image.new("RGBA", SIZE)
        ImageDraw.Draw(overlay).polygon(polygon, fill=color)
        base.alpha_composite(overlay)
    return base


def decorate(base, top):
    layer = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(layer)
    dots = (
        [(46, 136, 9, "#fbf3a8"), (466, 137, 8, "#ef71b3"), (1030, 151, 9, "#fb8bb9"),
         (1035, 222, 8, "#c8ecb0"), (991, 565, 7, "#ffe495")]
        if top else
        [(70, 1347, 8, "#f888b6"), (406, 1362, 7, "#f7ffff"), (935, 1357, 8, "#fbf8a3")]
    )
    squares = (
        [(45, 175, 17, "#ffa047"), (995, 371, 14, "#9aeffa")]
        if top else [(996, 1373, 16, "#fd9e4d")]
    )
    stars = (
        [(564, 101, 22, "#a0e7fb", 5), (81, 391, 20, "#ffd8ed", 5),
         (949, 536, 29, "#a8ecff", 4), (165, 606, 14, "#fceed3", 4)]
        if top else [(200, 1357, 18, "#ffe3ef", 5), (840, 1348, 16, "#d7f7ff", 5)]
    )
    for px, py, r, color in dots:
        draw.ellipse((px - r, py - r, px + r, py + r), fill=color)
    for px, py, diameter, color in squares:
        r = diameter / 2
        draw.rectangle((px - r, py - r, px + r, py + r), fill=color)
    for px, py, r, color, tips in stars:
        radii = cycle([r, r * (.43 if tips == 5 else .26)])
        vertices = []
        for i, radius in zip(range(2 * tips), radii):
            angle = -math.pi / 2 + i * math.pi / tips
            vertices.append((px + math.cos(angle) * radius, py + math.sin(angle) * radius))
        draw.polygon(vertices, fill=color)
    base.alpha_composite(layer)


def glyph_mask(text, font, weight):
    left, top, right, bottom = font.getbbox(text, stroke_width=weight)
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), text, font=font, fill=255, stroke_width=weight)
    return mask.crop(mask.getbbox())


def sticker_title(base, text):
    groups = re.findall(r"[A-Za-z0-9]+|[^\s]", text)
    blocks = []
    for group, angle in zip(groups, cycle([8, -4, 5, -8, 3, -5])):
        latin = group.isascii() and group.isalnum()
        font = ImageFont.truetype(str(DISPLAY if latin else CJK), 272)
        ink = glyph_mask(group, font, 0 if latin else 5)
        if not ink.width or not ink.height:
            continue
        blocks.append((ink, angle, max(.37, min(3, ink.width / ink.height if latin else .98))))
    if not blocks:
        raise ValueError("主标题需要可见文字。")

    weights = sum(weight for _, _, weight in blocks)
    available = min(955, round(246 * weights))
    height = min(235, round(available / weights * 1.06))
    title = Image.new("RGBA", SIZE)
    cursor = (WIDTH - available) / 2
    for index, (ink, angle, weight) in enumerate(blocks):
        width = max(1, round(weight * available / weights))
        letter = ink.resize((max(1, width - 3), height), LANCZOS)
        letter = ImageOps.expand(letter, border=8).rotate(
            angle, expand=True, resample=Image.Resampling.BICUBIC,
        )
        color = "#fffdf6" if index < (len(blocks) + 1) // 2 else "#89ddf3"
        if blocks[0][2] > 1.08:
            color = "#fffdf6" if index == 0 else "#89ddf3"
        center_x = cursor + width / 2
        center_y = 233 + (index % 2) * 12
        title.alpha_composite(tint(letter, color), (
            round(center_x - letter.width / 2), round(center_y - letter.height / 2),
        ))
        cursor += width
    alpha = title.getchannel("A")
    shadow = shift(alpha, 8, 13).filter(ImageFilter.GaussianBlur(5)).point(lambda value: round(value * .58))
    base.alpha_composite(tint(shadow, "#482718"))
    base.alpha_composite(title)


def line_mask(text, size, weight, max_width, max_height):
    sans = ImageFont.truetype(str(CJK), size)
    latin = ImageFont.truetype(str(LATIN), size)
    groups = re.findall(r"[A-Za-z0-9]+|\s+|[^\s]", text)
    cursor = 0
    positions = []
    for group in groups:
        font = latin if group.isascii() and group.isalnum() else sans
        positions.append((cursor, group, font))
        cursor += round(font.getlength(group))
    mask = Image.new("L", (cursor + size, size * 3))
    draw = ImageDraw.Draw(mask)
    for offset, group, font in positions:
        if not group.isspace():
            draw.text((size // 2 + offset, size), group, font=font, anchor="ls",
                      fill=255, stroke_width=weight, stroke_fill=255)
    mask = mask.crop(mask.getbbox())
    if not mask.width or not mask.height:
        raise ValueError("封面文字需要可见字形。")
    ratio = min(max_width / mask.width, max_height / mask.height)
    return mask.resize((max(1, round(mask.width * ratio)), max(1, round(mask.height * ratio))), LANCZOS)


def label(base, text, y, size, width, height, fill, border, stroke):
    ink = line_mask(text, size, 3, width, height)
    mask = shift(ink, (WIDTH - ink.width) // 2, y)
    outline = mask.filter(ImageFilter.MaxFilter(stroke * 2 + 1))
    shadow = shift(outline, 1, 7).filter(ImageFilter.GaussianBlur(2)).point(lambda value: round(value * .37))
    base.alpha_composite(tint(shadow, "#3a697c"))
    base.alpha_composite(tint(outline, border))
    base.alpha_composite(tint(mask, fill))


def compose(frame, portrait, pos, title, subtitle, detail):
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    x /= WIDTH
    y /= HEIGHT
    canvas = backdrop(frame, x, y)
    decorate(canvas, top=True)
    sticker_title(canvas, title)

    edge = shift(portrait.getchannel("A"), *pos)
    outline = edge.filter(ImageFilter.MaxFilter(43)).filter(ImageFilter.GaussianBlur(.38))
    canvas.alpha_composite(tint(outline, "#80d7f0"))
    canvas.alpha_composite(portrait, pos)

    fade = np.clip((y - .63) / .35, 0, 1)
    fade = fade ** 2 * (3 - 2 * fade)
    start, end = np.array([121, 208, 235]), np.array([151, 227, 244])
    color = start + (end - start) * np.clip((x - .03) * .34, 0, 1)[:, :, None]
    footer = np.concatenate((color, (fade * 255)[:, :, None]), axis=2)
    canvas.alpha_composite(Image.fromarray(np.uint8(footer)))

    label(canvas, subtitle, 1025 if detail else 1090, 120, 925, 115, "#fffefb", "#66bddf", 7)
    if detail:
        label(canvas, detail, 1174, 95, 868, 77, "#102e41", "#9de7f7", 3)
    decorate(canvas, top=False)
    return canvas.convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="原片或人像照片")
    parser.add_argument("output", type=Path, help="新建封面 PNG")
    parser.add_argument("--at", type=float, help="原片取帧秒数。照片省略此项")
    parser.add_argument("--title", required=True, help="顶部主标题")
    parser.add_argument("--subtitle", required=True, help="下方悬念或结果")
    parser.add_argument("--detail", default="", help="可选的一行具体信息")
    args = parser.parse_args()
    try:
        if args.at is not None and (not math.isfinite(args.at) or args.at < 0):
            raise ValueError("取帧秒数须为大于或等于 0 的有限数值。")
        if args.output.suffix.lower() != ".png":
            raise ValueError("输出文件须使用 .png 扩展名。")
        if args.output.exists():
            raise FileExistsError(f"输出已存在，请使用新文件名：{args.output}")
        if not args.title.strip() or not args.subtitle.strip():
            raise ValueError("主标题和下方标题不能为空。")
        with tempfile.TemporaryDirectory(prefix="douyin-cover-") as directory:
            root = Path(directory)
            frame = read_frame(args.source, args.at, root)
            portrait, pos = cutout(frame, root)
            cover = compose(frame, portrait, pos, args.title.strip(), args.subtitle.strip(), args.detail.strip())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as file:
            cover.save(file, "PNG")
        print(args.output.resolve())
    except UnidentifiedImageError:
        parser.exit(1, "无法读取照片。视频输入请用 --at 指定取帧秒数。\n")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
