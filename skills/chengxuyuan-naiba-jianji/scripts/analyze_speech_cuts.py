#!/usr/bin/env python3
"""Report likely Mandarin filler, repetition, and long-pause edit candidates.

The input is a word-timed ASR JSON containing either a top-level ``words`` list
or ``segments`` with ``words`` lists. Times use the source audio clock. Findings
are review candidates only and never authorize automatic deletion.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any


FILLER_PHRASES = (
    "就是说", "怎么说", "你知道", "然后呢", "其实呢", "那个啥",
    "就是", "然后", "其实", "这个", "那个", "对吧", "你看",
    "嗯", "呃", "额", "诶", "啊",
)
PUNCTUATION = re.compile(r"[\s，。！？、；：,.!?;:'\"“”‘’（）()\[\]{}<>…—_-]+")


def normalize(text: str) -> str:
    """Normalize ASR tokens for exact candidate matching."""
    return PUNCTUATION.sub("", text).lower()


def collect_words(data: dict[str, Any]) -> list[dict[str, Any]]:
    raw_words = data.get("words")
    if raw_words is None:
        raw_words = [
            word
            for segment in data.get("segments", [])
            for word in segment.get("words", [])
        ]

    words = []
    for index, word in enumerate(raw_words):
        if not isinstance(word, dict):
            continue
        text = str(word.get("word") or word.get("text") or "").strip()
        if not normalize(text):
            continue
        try:
            start = float(word["start"])
            end = float(word["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end < start:
            continue
        words.append({
            "source_index": index,
            "text": text,
            "normalized": normalize(text),
            "start": start,
            "end": end,
        })
    words.sort(key=lambda item: (item["start"], item["end"]))
    return words


def find_fillers(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = []
    phrases = sorted(FILLER_PHRASES, key=len, reverse=True)
    for index in range(len(words)):
        for phrase in phrases:
            joined = ""
            for end_index in range(index, min(index + 5, len(words))):
                joined += words[end_index]["normalized"]
                if joined == phrase:
                    candidates.append({
                        "type": "possible_filler",
                        "start": words[index]["start"],
                        "end": words[end_index]["end"],
                        "text": "".join(item["text"] for item in words[index:end_index + 1]),
                        "context_before": "".join(item["text"] for item in words[max(0, index - 4):index]),
                        "context_after": "".join(item["text"] for item in words[end_index + 1:end_index + 5]),
                        "reason": "常见口水词候选，需结合语义确认",
                    })
                    break
                if len(joined) > len(phrase) or not phrase.startswith(joined):
                    break
    return candidates


def find_repetitions(words: list[dict[str, Any]], max_tokens: int = 12) -> list[dict[str, Any]]:
    candidates = []
    index = 1
    while index < len(words):
        longest = 0
        limit = min(max_tokens, index)
        for count in range(limit, 0, -1):
            previous = words[index - count:index]
            repeated = words[index:index + count]
            if len(repeated) != count:
                continue
            if not all(item["normalized"] for item in previous + repeated):
                continue
            if [item["normalized"] for item in previous] != [item["normalized"] for item in repeated]:
                continue
            gap = repeated[0]["start"] - previous[-1]["end"]
            if gap > 1.5 or gap < -0.1:
                continue
            longest = count
            break

        if longest:
            previous = words[index - longest:index]
            repeated = words[index:index + longest]
            candidates.append({
                "type": "possible_repetition",
                "start": repeated[0]["start"],
                "end": repeated[-1]["end"],
                "text": "".join(item["text"] for item in repeated),
                "previous_text": "".join(item["text"] for item in previous),
                "context_before": "".join(item["text"] for item in words[max(0, index - longest - 3):index - longest]),
                "context_after": "".join(item["text"] for item in words[index + longest:index + longest + 4]),
                "reason": "紧邻内容出现完全重复，需确认是口误/重启还是有意强调",
            })
            index += longest
        else:
            index += 1
    return candidates


def find_stretched_words(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # A long token may hide a restart or silence. Keep its true ASR boundaries.
    flagged = []
    for word in words:
        duration = word["end"] - word["start"]
        if duration + 1e-9 >= max(0.45, 0.28 * len(word["normalized"])):
            flagged.append({
                "type": "stretched_word_review", "text": word["text"],
                "start": word["start"], "end": word["end"], "duration": round(duration, 4),
                "reason": "长词时间戳可能合并了多次发音或静音，请另做短窗复核",
            })
    return flagged


def find_pauses(words: list[dict[str, Any]], threshold: float) -> list[dict[str, Any]]:
    candidates = []
    if not words:
        return candidates
    previous = words[0]
    for following in words[1:]:
        gap = following["start"] - previous["end"]
        if gap > 0 and gap + 1e-9 >= threshold:
            candidates.append({
                "type": "long_pause",
                "start": previous["end"],
                "end": following["start"],
                "duration": round(gap, 3),
                "previous_text": previous["text"],
                "next_text": following["text"],
                "reason": "逐词时间戳显示语音间隔达到阈值，需听看确认是否压短",
            })
        if following["end"] > previous["end"]:
            previous = following
    return candidates


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="ASR JSON containing word timestamps")
    parser.add_argument("--pause-threshold", type=float, default=0.5,
                        help="Report pauses at least this many seconds (default: 0.5)")
    parser.add_argument("--output", type=Path,
                        help="Write JSON report here instead of standard output")
    args = parser.parse_args()
    if not math.isfinite(args.pause_threshold) or args.pause_threshold < 0:
        parser.error("--pause-threshold must be nonnegative")

    data = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        parser.error("Expected an ASR object with words[] or segments[].words[]")
    words = collect_words(data)
    if not words:
        parser.error("No usable word timestamps. Provide words[] or segments[].words[].")
    if args.output and args.output.resolve() == args.input.resolve():
        parser.error("Use a separate report path to protect the input")
    report = {
        "profile": "speech-cut-candidates/1",
        "source": str(args.input),
        "word_count": len(words),
        "pause_threshold_seconds": args.pause_threshold,
        "automatic_deletion": False,
        "candidates": sorted(
            find_fillers(words) + find_repetitions(words) + find_stretched_words(words) + find_pauses(words, args.pause_threshold),
            key=lambda item: (item["start"], item["end"], item["type"]),
        ),
        "review_note": "ASR and timestamps are candidate evidence only. Listen to source audio and preserve intentional emphasis, breath, hesitation, and meaning.",
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
