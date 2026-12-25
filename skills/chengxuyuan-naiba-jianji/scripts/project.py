#!/usr/bin/env python3
"""Initialize a project or compile a checked edit.json into a HyperFrames timeline."""
from argparse import ArgumentParser
from html import escape
import json
import math
from pathlib import Path
import shutil
import subprocess
from urllib.parse import quote

SKILL = Path(__file__).resolve().parents[1]
ASSETS = ("board.jpg", "graphics.css", "graphics.js", "gsap.min.js",
          "sweep.wav", "ping.wav", "hit.wav")
STILLS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEOS = {".mp4", ".webm"}


def initialize(project):
    project.mkdir(parents=True)
    (project / "assets").mkdir()
    for name in ASSETS:
        shutil.copy2(SKILL / "assets" / name, project / "assets")
    shutil.copytree(SKILL / "assets/font", project / "assets/font")
    for name in ("style.css", "timeline.js", "hyperframes.json", "materials.json"):
        shutil.copy2(SKILL / "template" / name, project)
    shutil.copy2(SKILL / "template/edit.example.json", project / "edit.example.json")
    shutil.copytree(SKILL / "licenses", project / "licenses")
    (project / "edit.json").write_text(json.dumps({
        "title": "", "chapters": [], "diagrams": [], "pips": [],
        "captions": [], "follow": None, "effects": [],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Project initialized: {project}")


def input_asset(project, name, extensions):
    local = Path(name)
    path = (project / local).resolve()
    if local.is_absolute() or not path.is_relative_to(project / "assets"):
        raise ValueError(f"Use a file inside project/assets: {name}")
    if path.suffix.lower() not in extensions or not path.is_file():
        raise ValueError(f"Missing or unsupported asset: {name}")
    return path


def number(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError(f"Expected a finite number: {value}")
    return value


def timeline(rows, duration, label, min_length=0):
    previous_end = 0
    for item in rows:
        start, end = number(item["at"]), number(item["end"])
        if not previous_end <= start < end <= duration + 1e-7 or end - start <= min_length:
            raise ValueError(f"Invalid or overlapping {label} at {start}–{end}; project is {duration:.3f}s")
        previous_end = end
    return rows


def stamp(value):
    n = round(value * 1000)
    return f"{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d},{n%1000:03d}"


def highlight(text, accent):
    if not accent:
        return escape(text)
    before, found, after = text.partition(accent)
    if not found:
        raise ValueError(f"Highlight is absent from text: {accent}")
    return f"{escape(before)}<em>{escape(found)}</em>{escape(after)}"


def timed(item, track):
    start, end = item["at"], item["end"]
    return f'data-track-index="{track}" data-start="{start:.8f}" data-duration="{end-start:.8f}"'


def probe(path, selector):
    args = ["ffprobe", "-v", "error", "-select_streams", selector,
            "-show_entries", "stream=width,height,avg_frame_rate,nb_frames,duration:stream_tags=alpha_mode:format=duration",
            "-of", "json", str(path)]
    data = json.loads(subprocess.check_output(args))
    if not data.get("streams"):
        raise ValueError(f"Missing required stream: {path.name} ({selector})")
    return data["streams"][0], data.get("format", {})


def compile_project(project, silent_fixture):
    edit = json.loads((project / "edit.json").read_text(encoding="utf-8"))
    video, _ = probe(input_asset(project, "assets/presenter.mp4", VIDEOS), "v:0")
    if (video["width"], video["height"], video["avg_frame_rate"]) != (1080, 1920, "30/1"):
        raise ValueError("Presenter must be oriented, 1080 × 1920 and 30 fps. Use conform.py.")
    duration = int(video["nb_frames"]) / 30
    chapters = timeline(edit.get("chapters", []), duration, "chapter", .33)
    diagrams = timeline(edit.get("diagrams", []), duration, "diagram", .45)
    pips = timeline(edit.get("pips", []), duration, "picture-in-picture", .33)
    captions = timeline(edit.get("captions", []), duration, "caption")
    follow = timeline([edit["follow"]] if edit.get("follow") else [], duration, "follow", .45)
    if follow:
        follow = [{"kind":"follow", "at":follow[0]["at"], "end":follow[0]["end"],
                   "items":[{"title":follow[0]["title"], "text":follow[0].get("text", ""),
                             "at":follow[0]["at"] + .08}]}]
    timeline(sorted([*chapters, *diagrams, *pips], key=lambda item: item["at"]),
             duration, "primary visual")
    chapters_html = []
    for i, clip in enumerate(chapters):
        content = highlight(clip["title"], clip.get("highlight"))
        eyebrow = escape(clip.get("eyebrow", ""))
        chapters_html.append(f'<div class="chapter" id="chapter-{i}"><small>{eyebrow}</small>{content}</div>')
        if clip.get("matte"):
            source = clip["matte"]
            matte, fmt = probe(input_asset(project, source, {".webm"}), "v:0")
            if matte.get("tags", {}).get("alpha_mode") != "1":
                raise ValueError(f"Missing alpha channel tag: {source}")
            if float(fmt["duration"]) + .034 < clip["end"] - clip["at"]:
                raise ValueError(f"Matte is shorter than its chapter: {source}")
            chapters_html.append(f'<video class="clip person-layer" id="matte-{i}" {timed(clip,2)} '
                                 f'src="{quote(source)}" muted playsinline></video>')
    pip_html = []
    for i, clip in enumerate(pips):
        source = clip["file"]
        asset = input_asset(project, source, STILLS | VIDEOS)
        tag = f'class="clip pip-media" id="pip-{i}" {timed(clip,3)} src="{quote(source)}"'
        title = escape(clip["title"])
        if asset.suffix.lower() in STILLS:
            pip_html.append(f'<img {tag} alt="{title}">')
        else:
            offset = number(clip.get("source_start", 0))
            _, fmt = probe(asset, "v:0")
            if offset < 0 or offset + clip["end"] - clip["at"] > float(fmt["duration"]) + .034:
                raise ValueError(f"Picture-in-picture duration exceeds the clip: {source}")
            pip_html.append(f'<video {tag} data-media-start="{offset:.6f}" muted playsinline></video>')
        pip_html.append(f'<div class="clip pip-label" id="pip-label-{i}" {timed(clip,4)}>{title}</div>')
    progress = edit.get("progress", [])
    for pip in pips:
        if "step" in pip and (type(pip["step"]) is not int or not 1 <= pip["step"] <= len(progress)):
            raise ValueError("A picture-in-picture step must refer to a label in progress.")
    if len(progress) > 6:
        raise ValueError("Use at most six labels in the portrait progress bar.")

    caption_html, srt = [], []
    for i, clip in enumerate(captions, 1):
        text = highlight(clip["text"], clip.get("highlight"))
        english = clip.get("en")
        translation = f'<div class="en">{escape(english)}</div>' if english else ""
        caption_html.append(f'<div class="clip caption" id="caption-{i}" {timed(clip,7)}>'
                            f'<div>{text}{translation}</div></div>')
        line = clip["text"] + ("\n" + english if english else "")
        srt.append(f'{i}\n{stamp(clip["at"])} --> {stamp(clip["end"])}\n{line}\n')
    audio_html = []
    if not silent_fixture:
        voice, fmt = probe(input_asset(project, "assets/voice.wav", {".wav"}), "a:0")
        if abs(float(voice.get("duration", fmt.get("duration"))) - duration) > .09:
            raise ValueError("Voice and video durations differ by more than 90ms. Reconform the master.")
        audio_html.append(f'<audio class="clip" id="voice" {timed({"at":0,"end":duration},8)} '
                          'src="assets/voice.wav" data-volume="1"></audio>')
    effects = {"sweep":.31, "hit":.24, "ping":.20}
    last_end = 0
    for i, item in enumerate(edit.get("effects", [])):
        name, at, gain = item["name"], number(item["at"]), number(item.get("gain", .10))
        stop = at + effects[name]
        if not last_end <= at < stop <= duration or not 0 < gain <= .35:
            raise ValueError("Effects must be ordered, within duration, and have gain in (0, 0.35].")
        last_end = stop
        audio_html.append(f'<audio class="clip" id="effect-{i}" {timed({"at":at,"end":stop},9)} '
                          f'src="assets/{name}.wav" data-volume="{gain}"></audio>')
    html = (SKILL / "template/layout.html").read_text(encoding="utf-8")
    html = html.replace("<title>黑金口播</title>", f'<title>{escape(edit.get("title") or "黑金口播")}</title>')
    fields = {"DURATION":f"{duration:.8f}", "CHAPTERS":"\n  ".join(chapters_html),
              "PIPS":"\n  ".join(pip_html), "CAPTIONS":"\n  ".join(caption_html),
              "AUDIO":"\n  ".join(audio_html)}
    for key, content in fields.items():
        html = html.replace(f"@@{key}@@", content)
    timing = {"duration":duration,"diagrams":diagrams,"chapters":chapters,"pips":pips,"follow":follow,"progress":progress}
    (project / "index.html").write_text(html, encoding="utf-8")
    (project / "timing.js").write_text("window.EDIT_TIMING = " + json.dumps(timing, ensure_ascii=False) + ";\n", encoding="utf-8")
    (project / "字幕.srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"Timeline built: {duration:.3f}s, {len(captions)} captions")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "build"])
    parser.add_argument("project", type=Path)
    parser.add_argument("--silent-fixture", action="store_true", help="Only for visual template testing.")
    args = parser.parse_args()
    try:
        project = args.project.resolve()
        if args.command == "init":
            initialize(project)
        else:
            compile_project(project, args.silent_fixture)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
