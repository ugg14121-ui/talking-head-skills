#!/usr/bin/env python3
"""Build an editable 1080×1920 HyperFrames project from a timed edit plan."""
import argparse
from html import escape
import json
from math import isfinite
from pathlib import Path
import re
import shutil


TEMPLATE = Path(__file__).resolve().parents[1] / 'assets' / 'hyperframes'


def number(value, low, high, field):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or not low <= value <= high:
        raise ValueError(f'{field} must be between {low} and {high}')
    return value


def media_path(project, value):
    path = Path(value)
    target = (project / path).resolve()
    if path.is_absolute() or project not in target.parents or not target.is_file():
        raise ValueError(f'Media must exist within the project: {value}')
    return escape(path.as_posix(), quote=True)


def ordered_intervals(events, duration, name, min_length):
    previous_end = 0
    for index, item in enumerate(events, 1):
        label = f'{name}[{index}]'
        start = number(item['start'], previous_end, duration, f'{label}.start')
        end = number(item['end'], start, duration, f'{label}.end')
        if end - start + 1e-8 < min_length:
            raise ValueError(f'{label} needs at least {min_length:g} seconds')
        previous_end = end


def small(text):
    return f'<small>{escape(text)}</small>' if text else ''


def scene_markup(scene, index, duration, project):
    start, end = scene['start'], scene['end']
    layout = scene.get('layout', 'chain')
    if layout not in ('chain', 'steps'):
        raise ValueError(f'Scene {index}: unknown layout {layout}')
    last_entry = end if end == duration else end - .62
    entries = scene.get('nodes', [])
    if len(entries) > 3:
        raise ValueError(f'Scene {index}: use up to three nodes per diagram')
    nodes = []
    for order, node in enumerate(entries):
        at = number(node['at'], start, last_entry - .15, 'node.at')
        if order and at < entries[order - 1]['at']:
            raise ValueError(f'Scene {index}: nodes must enter in order')
        if order and layout == 'chain':
            nodes.append(f'<i class="wire" data-at="{at}"></i>')
        picture = ''
        if node.get('image'):
            picture = f'<img src="{media_path(project, node["image"])}" alt="">'
        nodes.append(f'<div class="node" style="--order:{order}" data-at="{at}">{picture}'
                     f'{escape(node["label"])}{small(node.get("en", ""))}</div>')
    media = scene.get('media')
    media_id = ''
    video = ''
    figure = ''
    if media:
        path = media_path(project, media['file'])
        at = number(media.get('at', start + .38), start, last_entry - .15, 'media.at')
        if media['kind'] == 'video':
            media_id = f'evidence-{index}'
            trim = number(media.get('source_start', 0), 0, 1e6, 'media.source_start')
            video = (f'<video id="{media_id}" class="clip source-video" src="{path}" muted playsinline '
                     f'data-at="{at}" data-start="{at}" data-duration="{end-at:.6f}" data-media-start="{trim}" '
                     'data-track-index="4"></video>')
        elif media['kind'] == 'image':
            figure = f'<img class="media" src="{path}" data-at="{at}" alt="{escape(media.get("alt", ""), quote=True)}">'
        else:
            raise ValueError(f'Scene {index}: media.kind must be image or video')
        figure += f'<div class="credit" data-at="{at}">{escape(media["credit"])}</div>'
    if not (nodes or media):
        raise ValueError(f'Scene {index}: add nodes or media')
    title = escape(scene.get('title', ''))
    heading = ''
    if title:
        heading = (f'<div class="scene-heading" data-at="{start + .35}">'
                   f'{title}{small(scene.get("en", ""))}</div>')
    classes = f'scene {layout}' + (' has-media' if media else '')
    returns = 'yes' if end < duration else 'no'
    return (f'<section class="{classes}" data-begin="{start}" data-stop="{end}" '
            f'data-returns="{returns}" data-video="{media_id}">'
            f'{heading}{figure}<div class="nodes">{"".join(nodes)}</div></section>{video}')


def headline_markup(item):
    position = item.get('position', 'center')
    if position not in ('center', 'left'):
        raise ValueError('titles.position must be center or left')
    chinese = item['zh']
    english = item.get('en', '')
    size = min(148 if position == 'center' else 110, int((1050 if position == 'center' else 620) / max(1, len(chinese))))
    letters = ''.join(f'<span class="headletter">{escape(c) if not c.isspace() else "&nbsp;"}</span>' for c in chinese)
    subline = f'<span class="cursive">{escape(english)}</span>' if english else ''
    return (f'<div class="headline {position}" style="--title-size:{size}px" data-at="{item["start"]}" '
            f'data-stop="{item["end"]}"><span class="headword">{letters}</span>{subline}</div>')


def caption_markup(item):
    chinese, english = item['zh'], item.get('en', '')
    units = sum(1 if ord(character) > 127 else .64 for character in chinese)
    size = max(48, min(61, int(880 / max(1, units))))
    subline = f'<div class="en">{escape(english)}</div>' if english else ''
    return (f'<div class="caption" style="--caption-size:{size}px" data-at="{item["start"]}" data-stop="{item["end"]}">'
            f'<div class="zh">{escape(chinese)}</div>{subline}</div>')


def srt_time(seconds):
    whole, ms = divmod(round(seconds * 1000), 1000)
    minutes, sec = divmod(whole, 60)
    hours, minute = divmod(minutes, 60)
    return f'{hours:02}:{minute:02}:{sec:02},{ms:03}'


def build(plan_path, output, gsap):
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    project = output.resolve()
    assets = project / 'assets'
    created = [project / name for name in ('index.html', 'style.css', 'motion.js', '双语字幕.srt')]
    created += [assets / 'charcoal.jpg', assets / 'gsap.min.js']
    for path in created:
        if path.exists():
            raise FileExistsError(f'Project file already exists: {path}')
    duration = number(plan['duration'], .5, 86400, 'duration')
    if abs(duration * 30 - round(duration * 30)) > .002:
        raise ValueError('duration must match the edited 30 fps picture frame count')
    scale = number(plan.get('circle_scale', .56), .3, 1, 'circle_scale')
    size = 308 / scale
    x, y = plan.get('face_center', [544, 906])
    x = number(x, 0, 1080, 'face_center.x')
    y = number(y, 0, 1920, 'face_center.y')
    crop = [max(0, min(x - size / 2, 1080 - size)), max(0, min(y - size / 2, 1920 - size)), size]
    captions = plan['captions']
    titles = plan.get('titles', [])
    scenes = plan.get('scenes', [])
    if not captions:
        raise ValueError('Add Chinese and English captions for the full narration')
    for index, caption in enumerate(captions, 1):
        if not isinstance(caption.get('zh'), str) or not caption['zh'].strip():
            raise ValueError(f'captions[{index}].zh must contain Chinese text')
        if not isinstance(caption.get('en'), str) or not caption['en'].strip():
            raise ValueError(f'captions[{index}].en must contain its English translation')
    if not titles:
        raise ValueError('Add at least one gold serif emphasis title')
    for index, title in enumerate(titles, 1):
        if not isinstance(title.get('zh'), str) or not title['zh'].strip():
            raise ValueError(f'titles[{index}].zh must contain title text')
    if not scenes:
        raise ValueError('Add a diagram scene so the speaker transitions into the circle window')
    if scenes[0]['start'] < 2:
        raise ValueError('The first diagram scene must begin at or after the 2-second full-screen opening')
    diagram_scenes = [scene for scene in scenes if len(scene.get('nodes', [])) >= 2]
    if not diagram_scenes:
        raise ValueError('Add a diagram scene with at least two nodes on the charcoal background')
    for scene_index, scene in enumerate(diagram_scenes, 1):
        for node_index, node in enumerate(scene['nodes'], 1):
            if not isinstance(node.get('label'), str) or not node['label'].strip():
                raise ValueError(f'diagram {scene_index} node {node_index} needs a label')
    ordered_intervals(captions, duration, 'captions', 1 / 30)
    ordered_intervals(titles, duration, 'titles', .8)
    ordered_intervals(scenes, duration, 'scenes', 1.5)
    effects = []
    for index, effect in enumerate(plan.get('effects', []), 60):
        source = media_path(project, effect['file'])
        start = number(effect['at'], 0, duration - .02, 'effect.at')
        length = min(number(effect['duration'], .02, 60, 'effect.duration'), duration - start)
        volume = number(effect.get('volume', .7), 0, 2, 'effect.volume')
        effects.append(f'<audio id="effect-{index}" src="{source}" data-start="{start}" '
                       f'data-duration="{length:.6f}" data-track-index="{index}" data-volume="{volume}"></audio>')
    settings = json.dumps({'duration': duration, 'crop': crop, 'scale': scale})
    replacements = {
        'TITLE': escape(plan['title']),
        'DURATION': str(duration),
        'SPEAKER': media_path(project, plan['video']),
        'VOICE': media_path(project, plan['voice']),
        'SCENES': '\n  '.join(scene_markup(scene, i, duration, project) for i, scene in enumerate(scenes)),
        'TITLES': '\n  '.join(headline_markup(item) for item in titles),
        'CAPTIONS': '\n  '.join(caption_markup(item) for item in captions),
        'EFFECTS': '\n  '.join(effects),
        'SETTINGS': settings,
    }
    index = re.sub(r'__([A-Z]+)__', lambda match: replacements[match[1]], (TEMPLATE / 'index.html.in').read_text())
    subtitles = []
    for number_in_file, item in enumerate(captions, 1):
        time_range = srt_time(item['start']) + ' --> ' + srt_time(item['end'])
        lines = [str(number_in_file), time_range, item['zh']]
        if item.get('en'):
            lines.append(item['en'])
        subtitles.append('\n'.join(lines))
    library = gsap.read_bytes()
    if len(library) < 10000 or b'GSAP' not in library[:1000]:
        raise ValueError('Pass a local gsap.min.js build')
    assets.mkdir(parents=True, exist_ok=True)
    (assets / 'gsap.min.js').write_bytes(library)
    shutil.copyfile(TEMPLATE / 'assets' / 'charcoal.jpg', assets / 'charcoal.jpg')
    for name in ('style.css', 'motion.js'):
        shutil.copyfile(TEMPLATE / name, project / name)
    (project / 'index.html').write_text(index, encoding='utf-8')
    (project / '双语字幕.srt').write_text('\n\n'.join(subtitles) + '\n', encoding='utf-8')
    print(project / 'index.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('project', type=Path)
    parser.add_argument('--gsap', type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args.plan, args.project, args.gsap)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.exit(1, f'{error}\n')
