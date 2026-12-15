#!/usr/bin/env python3
"""Extract both effects from the original 112-second cut of 无限可能."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt


RATE = 48_000


def sample(seconds):
    return round(seconds * RATE)


def bandpass(sound, low, high, order):
    coefficients = butter(order, [low, high], fs=RATE, btype='bandpass', output='sos')
    return sosfiltfilt(coefficients, sound)


def pcm_effect(sound, peak_db, fade_seconds):
    fade_length = sample(fade_seconds)
    fade = np.sin(np.linspace(0, np.pi / 2, fade_length)) ** 2
    sound *= 10 ** (peak_db / 20) / np.max(np.abs(sound))
    sound[:fade_length] *= fade
    sound[-fade_length:] *= fade[::-1]
    return np.int16(np.stack([sound, sound * .91], axis=-1) * 32767)


def extract(source, destination):
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-i', str(source), '-map', '0:a:0',
        '-ac', '2', '-ar', str(RATE), '-f', 'f32le', '-',
    ])
    channels = np.frombuffer(raw, dtype='<f4').reshape(-1, 2)
    if not 111.8 <= len(channels) / RATE <= 112.9:
        raise ValueError('需要《无限可能》112.3 秒版原片音轨')
    side = bandpass((channels[:, 0] - channels[:, 1]) * .5, 100, 8800, 3)

    # These two instances align at their sample boundaries in the reference.
    length = sample(.41)
    first = side[sample(38.41):sample(38.41) + length]
    repeated = side[sample(58.01):sample(58.01) + length]
    if np.max(np.abs(first)) < .0001 or np.max(np.abs(repeated)) < .0001:
        raise ValueError('可用的左右声道差信号过弱')
    if np.corrcoef(first, repeated)[0, 1] < .85:
        raise ValueError('未匹配参考片中两处已知扫动声，请核对片源版本')
    relative_gain = np.dot(first, repeated) / np.dot(first, first)
    whoosh = (first + repeated / relative_gain) / 2

    # Window the recorded tone and retain its three measured audible bands.
    start, end = sample(54.39), sample(54.72)
    padding = sample(.12)
    region = side[start - padding:end + padding]
    tone = sum(bandpass(region, low, high, 2) for low, high in [(286,314), (576,624), (1168,1232)])
    if np.max(np.abs(tone)) < .0001:
        raise ValueError('没有找到参考片中的电子提示音')
    tone = tone[padding:-padding]

    paths = [destination / 'reference-whoosh.wav', destination / 'reference-tick.wav']
    for path in paths:
        if path.exists():
            raise FileExistsError(f'输出已存在：{path}')
    destination.mkdir(parents=True, exist_ok=True)
    wavfile.write(paths[0], RATE, pcm_effect(whoosh, -18.5, .013))
    wavfile.write(paths[1], RATE, pcm_effect(tone, -20, .017))
    for path in paths:
        print(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference_mp4', type=Path)
    parser.add_argument('output_dir', type=Path)
    args = parser.parse_args()
    try:
        extract(args.reference_mp4, args.output_dir)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{error}\n')
