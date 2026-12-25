# 使用统一模板

标准工程为 1080 × 1920，30 fps。需要 Python 3.10+、有 libx264/libvpx 的 FFmpeg 与 FFprobe、Node.js 22.19+，首次运行 HyperFrames 时按需取得浏览器运行环境。锁定 HyperFrames 0.10.46、GSAP 3.15.0 和本地 Noto Sans SC Variable 5.3.2。无需额外安装其他剪辑技能。Python 命令在 Windows 可以使用 `py -3`。

## 建工程和处理母片

```bash
python3 "<技能目录>/scripts/project.py" init "本期工程"
python3 "<技能目录>/scripts/conform.py" "原片.mp4" "本期工程" --keep "审核过的保留区间.json"
```

省略 `--keep` 会整体保留源片。conform.py 适用于单机位 SDR 口播，默认按中间取景裁到竖屏，按 30 帧切统一的音画区间，输出 `assets/presenter.mp4` 和 `assets/voice.wav`，并写源片映射。多个片段重排、色彩处理、外部原声和定制取景可先在编辑器完成，再导出相同规格的视频和同起点原声放入工程。

对于头后大字，用 `python3 "<技能目录>/scripts/person-matte.py" "本期工程/assets/presenter.mp4" "本期工程/assets/chapter.webm" --start-frame 12 --frames 63` 导出 0.4–2.5 秒对应前景。只在 macOS 上调用 Vision 脚本。其他平台输出同帧透明 VP9 WebM，按[人像遮挡指南](motion.md)检查。

## 编辑和导出

工程内 edit.json 初始化为空，edit.example.json 演示时间与数据结构。所有时间使用**已精剪的成片秒数**。

| 字段 | 数据 |
| --- | --- |
| chapters | 每项有 at、end、title，可填 highlight、eyebrow、matte。matte 是成片同帧透明素材的工程路径。 |
| captions | 每项有 at、end、text，可填 highlight 和 en。突出词须出现在原文。 |
| diagrams | 见[现有组件](components.md)。at 和 end 控制整页，items.at 是各项触发时间。 |
| pips | 每项有 at、end、title、file。支持 PNG、JPG、WebP、MP4、WebM；视频可填 source_start。可填从 1 开始的 step。 |
| progress | 可选，最多六条短标签。画中画填写 step 时，对应标签点亮。 |
| follow | 可留 null。用时填 at、end、title、text，使用本期账号。 |
| effects | 按时间填写 at、name、gain。name 可取 sweep、hit、ping。默认 gain 为 0.10。 |

章节、图解与画中画使用主画面时间轴，按先后顺序排布。检查状态可借组件 `steps` 的 `state` 表示。字幕可以同时覆盖各种布局。素材准备时先裁切姓名、地址、账号或聊天内容，若同一内容被跨镜头引用，逐段检查是否都已处理。把实际使用的资料记到 materials.json。

```bash
python3 "<技能目录>/scripts/project.py" build "本期工程"
cd "本期工程"
npx --yes hyperframes@0.10.46 preview
npx --yes hyperframes@0.10.46 render --crf 17 --keyframe-interval 2 --output 成片.mp4
```

build 生成 index.html、timing.js 与字幕.srt。重跑 build 会重建这三个文件。可在 edit.json 迭代时间，也可在 style.css 和 timeline.js 定制。若直接改了生成文件，导出前保存改动或移回源模板。

要验证安装，可用自己的 12 秒或更长竖屏素材，复制 edit.example.json 为 edit.json，提供 assets/sample.png 作为画中画素材，再运行 build 和 render。示例中的字幕和名称只用于检查布局与动效。
