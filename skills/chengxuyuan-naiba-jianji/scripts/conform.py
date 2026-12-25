#!/usr/bin/env python3
"""Produce synchronized portrait video and original voice from reviewed keep ranges."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path
import subprocess


def run(source, project, keep_file):
    if not (project / "assets").is_dir():
        raise ValueError("Initialize the project before conforming media.")
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration:format=duration",
        "-of", "json", str(source),
    ]))
    video = next(stream for stream in data["streams"] if stream["codec_type"] == "video")
    audio = next(stream for stream in data["streams"] if stream["codec_type"] == "audio")
    stop = min(float(stream.get("duration", data["format"]["duration"])) for stream in (video, audio))
    frame_limit = math.floor(stop * 30 + .00001)
    keep = json.loads(keep_file.read_text(encoding="utf-8")) if keep_file else [[0, frame_limit/30]]
    if not keep:
        raise ValueError("Provide at least one keep range.")
    parts, mapping, history, last = [], [], 0, 0
    for i, (start, end) in enumerate(keep):
        a, b = round(start*30), round(end*30)
        if not last <= a < b <= frame_limit or b-a < 2:
            raise ValueError(f"Invalid or overlapping keep range: {start} – {end}")
        last = b
        elapsed = (b-a)/30
        parts.append(f"[v{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[vcut{i}]")
        parts.append(f"[a{i}]atrim=start={a/30:.8f}:end={b/30:.8f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.008,afade=t=out:st={elapsed-.008:.8f}:d=0.008[acut{i}]")
        mapping.append({"first_frame":a,"end_frame":b,"edit_frame":history,"frame_count":b-a})
        history += b-a
    count = len(keep)
    v_split = f"split={count}" + "".join(f"[v{i}]" for i in range(count))
    a_split = f"asplit={count}" + "".join(f"[a{i}]" for i in range(count))
    joined = "".join(f"[vcut{i}][acut{i}]" for i in range(count))
    filters = [
        "[0:v:0]setpts=PTS-STARTPTS,fps=30,"
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,setsar=1,format=yuv420p," + v_split,
        "[0:a:0]asetpts=PTS-STARTPTS,aresample=48000," + a_split,
        *parts, joined + f"concat=n={count}:v=1:a=1[vout][aout]",
    ]
    assets = project / "assets"
    v_temp, a_temp = assets / "presenter.build.mp4", assets / "voice.build.wav"
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-filter_complex_threads", "3", "-i", str(source),
           "-filter_complex", ";".join(filters), "-map", "[vout]", "-r", "30", "-c:v", "libx264",
           "-preset", "veryfast", "-crf", "16", "-movflags", "+faststart", str(v_temp),
           "-map", "[aout]", "-ac", "1", "-c:a", "pcm_s16le", str(a_temp)]
    try:
        subprocess.run(cmd, check=True)
        v_temp.replace(assets / "presenter.mp4")
        a_temp.replace(assets / "voice.wav")
    finally:
        v_temp.unlink(missing_ok=True)
        a_temp.unlink(missing_ok=True)
    (project / "cut-map.json").write_text(json.dumps(
        {"source":source.name, "fps":30, "frames":history, "kept":mapping},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {history} frames, {history/30:.3f}s")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("--keep", type=Path, help="JSON list of verified retained source-second ranges.")
    args = parser.parse_args()
    try:
        run(args.source, args.project, args.keep)
    except (ValueError, OSError, KeyError, TypeError, StopIteration, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
