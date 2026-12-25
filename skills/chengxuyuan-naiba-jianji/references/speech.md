# 原声精剪和字幕校订

1. 用 FFprobe 探测源片的显示方向、音轨、分辨率和帧率。记录片源与剪切决定。对横屏、人物靠边或 HDR 素材先确认竖屏取景与色彩处理，必要时先用编辑器输出转正、构图和色彩正确的母片。
2. 优先用本地中文多语言 ASR 输出真实逐词时间戳。Apple Silicon 可用 MLX Whisper，其他平台可用 Whisper 或已有逐词转写。可用示例命令 `whisper "原片.mp4" --model turbo --language zh --word_timestamps True --output_format json`。保留原识别和单独校订稿。
3. 运行 `python3 <技能目录>/scripts/analyze_speech_cuts.py source-asr.json --pause-threshold 0.5 --output candidates.json`。对疑似重启、异常长词和邻近停顿补做重叠短窗识别，区分同一发音与真实重说。候选脚本只定位，删除前逐项听看。保留否定、限定、强调、自然呼吸与必要停顿。
4. 用播放或波形确认剪点。对已审定的源片保留区间写 JSON，例如 `[[0, 3.2], [3.56, 8.1]]`，传给 conform.py。首尾及剪口检查辅音、词尾、跳切与同步。重排原话或多机位等更复杂的精剪可先在编辑器完成，再转正和分离原声。
5. 对精剪母片重新识别字幕并逐句校订。用成片时钟写编辑表，跨越剪点的字幕重新分段。核实专名、数值、单位、否定词及英文术语。保留原声，默认不变速。
