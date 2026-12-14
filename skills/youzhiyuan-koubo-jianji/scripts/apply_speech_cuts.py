#!/usr/bin/env python3
"""Apply confirmed source-clock deletions and write a new audio/video master."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path


def read_duration(media):
    result = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                                      'format=duration:stream=codec_type', '-of', 'json', str(media)])
    data = json.loads(result)
    if not {'audio', 'video'} <= {stream['codec_type'] for stream in data['streams']}:
        raise ValueError('Source must contain video and original audio')
    return float(data['format']['duration'])


def keep_ranges(cuts, duration, fps):
    end_frame = math.floor(duration * fps + 1e-5)
    removed = []
    for cut in sorted(cuts, key=lambda item: item['start']):
        start, end = float(cut['start']), float(cut['end'])
        if not (0 <= start < end <= duration + 1e-5):
            raise ValueError(f'Invalid cut: {cut}')
        first, last = round(start * fps), min(round(end * fps), end_frame)
        if last <= first:
            raise ValueError(f'Cut is shorter than one frame: {cut}')
        if removed and first <= removed[-1][1]:
            removed[-1][1] = max(removed[-1][1], last)
        else:
            removed.append([first, last])
    kept = []
    position = 0
    for first, last in removed:
        if position < first:
            kept.append((position, first))
        position = last
    if position < end_frame:
        kept.append((position, end_frame))
    if not kept:
        raise ValueError('The deletion plan removes the entire source')
    return kept


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('media', type=Path)
    parser.add_argument('--cuts', type=Path, required=True, help='JSON with confirmed cuts: {"cuts": [{"start": 1, "end": 2, "reason": "重复"}]}')
    parser.add_argument('--output', type=Path, required=True, help='New H.264 master MP4')
    parser.add_argument('--timeline', type=Path, required=True, help='Write source/mother time mapping JSON')
    parser.add_argument('--fps', type=int, default=30)
    args = parser.parse_args()
    if args.fps <= 0 or args.media.resolve() == args.output.resolve():
        parser.error('Choose a positive FPS and a new output path')
    duration = read_duration(args.media)
    cuts = json.loads(args.cuts.read_text())['cuts']
    kept = keep_ranges(cuts, duration, args.fps)
    filters = []
    mapping = []
    elapsed = 0
    for index, (first, last) in enumerate(kept):
        start, end = first / args.fps, last / args.fps
        filters.append(f'[0:v]setpts=PTS-STARTPTS,fps={args.fps},trim=start_frame={first}:end_frame={last},setpts=PTS-STARTPTS[v{index}]')
        filters.append(f'[0:a]asetpts=PTS-STARTPTS,atrim=start={start:.9f}:end={end:.9f},asetpts=PTS-STARTPTS[a{index}]')
        mapping.append(dict(source_start=start, source_end=end, master_start=elapsed, master_end=elapsed + end - start))
        elapsed += end - start
    inputs = ''.join(f'[v{index}][a{index}]' for index in range(len(kept)))
    filters.append(f'{inputs}concat=n={len(kept)}:v=1:a=1[joined_video][a]')
    total_frames = sum(last - first for first, last in kept)
    filters.append(f'[joined_video]fps={args.fps},tpad=stop_mode=clone:stop_duration={2 / args.fps:.9f},'
                   f'trim=end_frame={total_frames},setpts=PTS-STARTPTS[v]')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(args.media),
                    '-filter_complex', ';'.join(filters), '-map', '[v]', '-map', '[a]',
                    '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '192k', '-t', f'{elapsed:.9f}', '-movflags', '+faststart', str(args.output)], check=True)
    args.timeline.parent.mkdir(parents=True, exist_ok=True)
    args.timeline.write_text(json.dumps(dict(source=str(args.media), source_duration=duration, master_duration=elapsed,
                                            fps=args.fps, cuts=cuts, kept=mapping), ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
