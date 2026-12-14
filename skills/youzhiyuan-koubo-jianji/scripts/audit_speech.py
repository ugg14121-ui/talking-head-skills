#!/usr/bin/env python3
"""Audit a Mandarin talking-head recording for speech edits on its source clock."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

PAUSE = 0.5
FILLERS = {'嗯', '呃', '额', '啊', '那个', '就是', '怎么说', '你知道'}


def normalized(text):
    return re.sub(r'[^\w\u3400-\u9fff]', '', text).lower()


def words_from(result, offset=0):
    words = result.get('words')
    if words is None:
        words = [word for segment in result.get('segments', []) for word in segment.get('words', [])]
    return [dict(start=round(float(word['start']) + offset, 4),
                 end=round(float(word['end']) + offset, 4),
                 text=str(word.get('word', word.get('text', '')))) for word in words]


def candidates(words, source):
    findings = []
    tokens = []
    for word in words:
        text = normalized(word['text'])
        if not text:
            continue
        # Use characters for matching despite differences in ASR tokenization.
        step = (word['end'] - word['start']) / len(text)
        for index, char in enumerate(text):
            start = word['start'] + index * step
            tokens.append((char, round(start, 4), round(start + step, 4)))
        duration = word['end'] - word['start']
        if duration >= max(0.45, 0.28 * len(text)):
            findings.append(dict(type='stretched_word_review', start=word['start'], end=word['end'],
                                 text=word['text'], source=source))
        if text in FILLERS:
            findings.append(dict(type='filler_review', start=word['start'], end=word['end'],
                                 text=word['text'], source=source))
    text = ''.join(token[0] for token in tokens)
    position = 0
    while position < len(text) - 1:
        length = next((size for size in range(min(24, (len(text) - position) // 2), 0, -1)
                       if text[position:position + size] == text[position + size:position + size * 2]
                       and -0.1 <= tokens[position + size][1] - tokens[position + size - 1][2] <= 2.0), 0)
        if length:
            first = tokens[position:position + length]
            second = tokens[position + length:position + length * 2]
            findings.append(dict(type='repetition_review', start=first[0][1], end=second[-1][2],
                                 text=text[position:position + length],
                                 first=[first[0][1], first[-1][2]], second=[second[0][1], second[-1][2]],
                                 source=source))
            position += length * 2
        else:
            position += 1
    for previous, following in zip(words, words[1:]):
        gap = following['start'] - previous['end']
        if gap >= PAUSE - 1e-6:
            findings.append(dict(type='word_gap_review', start=previous['end'], end=following['start'],
                                 duration=round(gap, 4), text=previous['text'] + ' / ' + following['text'], source=source))
    return findings


def silence_ranges(media, noise):
    process = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(media), '-vn',
                              '-af', f'silencedetect=n={noise}dB:d={PAUSE}', '-f', 'null', '-'],
                             capture_output=True, text=True, check=True)
    return [dict(type='audio_silence_review', start=round(float(end) - float(duration), 4),
                 end=float(end), duration=float(duration), source='ffmpeg')
            for end, duration in re.findall(r'silence_end:\s*([\d.]+)\s*\|\s*silence_duration:\s*([\d.]+)', process.stderr)]


def transcribe(audio, model, offset=0):
    import mlx_whisper
    result = mlx_whisper.transcribe(audio, path_or_hf_repo=model, language='zh',
                                   word_timestamps=True, condition_on_previous_text=False, verbose=None)
    return dict(start=offset, text=result['text'], words=words_from(result, offset))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('media', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--model', default='mlx-community/whisper-large-v3-turbo', help='MLX Whisper model or cached local model directory')
    parser.add_argument('--asr', type=Path, help='Existing full source-clock word-timed ASR JSON')
    parser.add_argument('--noise', type=float, default=-36, help='Silence noise threshold in dBFS')
    args = parser.parse_args()
    import numpy as np
    raw = subprocess.check_output(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', str(args.media),
                                   '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'])
    audio = np.frombuffer(raw, dtype=np.float32)
    duration = len(audio) / 16000
    if args.asr:
        full_words = words_from(json.loads(args.asr.read_text()))
    else:
        full_words = transcribe(audio, args.model)['words']
    findings = candidates(full_words, 'full') + silence_ranges(args.media, args.noise)
    # Full-transcript ASR may suppress repetitions, so separately transcribe overlapping audio.
    windows = []
    for offset in np.arange(0, duration, 2.5):
        start = float(offset)
        end = min(start + 3.5, duration)
        if end - start < 0.25:
            break
        window = transcribe(audio[round(start * 16000):round(end * 16000)], args.model, start)
        window['end'] = round(end, 4)
        windows.append(window)
        findings.extend(candidates(window['words'], f'window:{start:.2f}'))
    # Keep every hypothesis with timing for targeted comparison. Never assume overlapping
    # windows contain two separate spoken occurrences just because their text is identical.
    report = dict(media=str(args.media), duration=round(duration, 4), pause_threshold_seconds=PAUSE,
                  words=full_words, windows=windows,
                  candidates=sorted(findings, key=lambda item: (item['start'], item['end'], item['type'])))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
