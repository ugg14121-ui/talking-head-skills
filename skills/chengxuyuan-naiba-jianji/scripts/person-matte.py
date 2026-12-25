#!/usr/bin/env python3
"""Extract a frame-aligned transparent foreground from a conformed video."""
import argparse
import json
from pathlib import Path
from shutil import copyfileobj
import subprocess
from tempfile import TemporaryDirectory


def run(*args):
    subprocess.run(args, check=True)


def video_info(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,nb_frames,avg_frame_rate:stream_tags=alpha_mode",
        "-of", "json", str(path),
    ])
    return json.loads(result)["streams"][0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start-frame", type=int, default=0)
    parser.add_argument("--frames", type=int, required=True)
    args = parser.parse_args()
    if args.start_frame < 0 or args.frames < 1 or args.output.suffix.lower() != ".webm":
        parser.error("Use a nonnegative start, at least one frame, and a .webm output.")
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Choose a new output in an existing directory.")
    info = video_info(args.input)
    if info["avg_frame_rate"] != "30/1":
        parser.error("Conform the master to 30 fps before selecting frame numbers.")
    end = args.start_frame + args.frames
    reported_count = info.get("nb_frames", "N/A")
    if reported_count.isdigit() and end > int(reported_count):
        parser.error("The requested frame range exceeds the source.")
    with TemporaryDirectory(prefix="naiba-matte-") as temp:
        work = Path(temp)
        clip = work / "clip.mp4"
        detector = work / "detector"
        mask = work / "mask.gray"
        foreground = work / "foreground.webm"
        run(
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(args.input), "-an",
            "-vf", (
                f"trim=start_frame={args.start_frame}:end_frame={end},"
                "settb=1/30,setpts=N,scale='min(720,iw)':-2,setsar=1,format=yuv420p"
            ), "-r", "30", "-fps_mode", "cfr", "-c:v", "libx264", "-bf", "0", "-crf", "16",
            "-preset", "veryfast", str(clip),
        )
        clip_info = video_info(clip)
        if int(clip_info["nb_frames"]) != args.frames:
            raise SystemExit("The extracted video has fewer frames than requested.")
        run("swiftc", "-O", "-parse-as-library", str(Path(__file__).with_name("detect-person.swift")), "-o", str(detector))
        with mask.open("wb") as masks:
            result = subprocess.run([str(detector), str(clip), str(args.frames)], stdout=masks, stderr=subprocess.PIPE, text=True, check=True)
        width, height, count = map(int, result.stderr.strip().splitlines()[-1].split())
        if count != args.frames or mask.stat().st_size != width * height * args.frames:
            raise SystemExit(f"Expected {args.frames} masks; got {count} masks ({width}×{height}, {mask.stat().st_size} bytes).")
        size = f"{clip_info['width']}:{clip_info['height']}"
        run(
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(clip), "-f", "rawvideo",
            "-pixel_format", "gray", "-video_size", f"{width}x{height}", "-framerate",
            "30", "-i", str(mask), "-filter_complex",
            f"[1:v]scale={size}:flags=bilinear,format=gray,geq=lum='clip((lum(X,Y)-18)*1.16,0,255)'[alpha];"
            "[0:v]format=yuva420p[color];[color][alpha]alphamerge[out]",
            "-map", "[out]", "-an", "-frames:v", str(args.frames), "-c:v", "libvpx-vp9",
            "-crf", "20", "-b:v", "0", "-deadline", "good", "-cpu-used", "4",
            "-auto-alt-ref", "0", "-pix_fmt", "yuva420p", str(foreground),
        )
        if video_info(foreground).get("tags", {}).get("alpha_mode") != "1":
            raise SystemExit("The encoded WebM does not advertise an alpha channel.")
        with args.output.open("xb") as output, foreground.open("rb") as incoming:
            copyfileobj(incoming, output)
    print(f"{args.output} | {args.frames} frames at 30 fps")


if __name__ == "__main__":
    main()
