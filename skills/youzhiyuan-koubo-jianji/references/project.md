# 工程使用

把 `assets/hyperframes/` 的文件放到本条视频的新工程目录。使用 Node.js 22+、npm、FFmpeg、FFprobe 和本机 HyperFrames。模板在 HyperFrames 0.9.84 验证。保持所有素材在工程的 `assets/` 下，使用简短的 ASCII 文件名。

准备 `assets/source.mp4` 和 `assets/voice.m4a`。如果确定了剪除或顺序调整，先完成这一版口播母片并用它重新对齐字幕。读取视频与音频流实际时长和音轨起点；导出叠层时保持视频与声音同一时间轴。对于起点一致的 AAC 音轨，可用 FFmpeg 无损抽出：

```bash
ffmpeg -i assets/source.mp4 -vn -c:a copy assets/voice.m4a
```

使用可嵌入的简体中文字体作为 `assets/caption.ttf`，覆盖本片所有文字。之前在 macOS 用本机 Heiti SC Medium 的字形近似样片。macOS 常见字体文件的简体字面索引为 1，使用之前先查实际字面。可用已安装 FontTools 提取本地渲染所需的子集。

```bash
python3 -m fontTools.subset '/System/Library/Fonts/STHeiti Medium.ttc' \
  --font-number=1 --text-file=edit.json --text='提问' --output-file=assets/caption.ttf
```

FontTools 同时指定 `--text-file` 与 `--text` 时会汇集两者字符。其他系统可用具有相应授权的本地字体，按 [样片样式与动效](reference-style.md) 检查字高和字宽。分享工程时仅分发拥有再分发权限的字库。

以本条口播为准写 `edit.json`。下例演示字段，时间为秒，示意文件名需要替换为实际资产。模块不适用时以空数组或 `null` 表示。

```json
{
  "title": "一条口播的标题",
  "duration": 8,
  "audioDuration": 8,
  "presenter": "assets/source.mp4",
  "voice": "assets/voice.m4a",
  "titles": [[0, 1, "问题是什么", "先看事实"]],
  "question": [0, 1, "一个短句", "另一个短句"],
  "chapters": [[1, 8, "两项数据"]],
  "broll": [[2, 4, "assets/web/site.jpg", "assets/web/site-bg.jpg", "公开实景"]],
  "cards": [[4, 8, "两个选项", ["甲", "乙"], [[4.8, "20人"], [6.8, "30人"]]]],
  "captions": [
    [1, 2, "先来看看"],
    [2, 4, "这是实景拍摄", "实景"],
    [4, 6, "第一项有", "20人", "大字", "20人"],
    [6, 8, "第二项有", "30人", "下行", "30人"]
  ],
  "captionMotion": {
    "slideInAt": [1],
    "emphasisAt": {"2": 2.45, "4": 4.8, "6": 6.8}
  }
}
```

- `captions` 每项是 `[起, 止, 基础文字, 重点词?, 版式?, 独立重点文本?]`。句内重点词填原句中的子串。独立重点使用 `大字` 或 `下行`，保留完整文字。重点出现时间用该条字幕的开始秒数作键，由逐词时间对齐。
- `slideInAt` 列出用左滑的字幕起点，其余默认为从下露出。两条相接字幕保留同一句基础文字时，只让新出现的重点词入场。数据卡与独立重点同屏时，两行字幕放到卡下。卡片边界落在某句字幕内时，可在边界拆分字幕项。
- `broll` 每项是 `[成片起, 成片止, 媒体路径, 同源背景图路径, 片内说明, 素材起点?]`。视频用浏览器可解码的 H.264 MP4，保持静音。按源片实测时长校对出点。背景图可另存低分辨率副本，使用中间清晰窗保留关键内容。
- 章节与总题共用一层，时间不能重叠。比较卡支持两列或三列。长句按语义拆分，每项对应充足的可读时间。
- 在工程内以 `materials.json` 或同等清单保存来源、许可、所用源片段与成片使用时间。最终成片不得依赖远程 URL。
- 模板自带 `assets/sfx/` 三种短音效，默认按动效同步生成 `sound-plan.json`。使用 `soundEffects` 字段关闭或自定义音效事件。具体触发、音量和提取来源见 [样片音效](sound-effects.md)。

在工程目录运行：

```bash
npm install --ignore-scripts --no-audit --no-fund
npm run build
npx hyperframes@0.9.84 lint .
npx hyperframes@0.9.84 snapshot . --at 0.5,2.5,4.9 --no-end
npx hyperframes@0.9.84 render . --fps 30 --quality delivery -o output.mp4
```

快照时间换成本片的提问、常规字幕入场和重点数字前后。作品较长时优先抽查章节交界、素材的入中出和音画同步。默认有音效时保留渲染后的混合音轨，并检查实际音量及峰值。关闭音效且仅保留原始音轨、视频时钟一致时，可以从口播母片重新无损封装音轨，再以 FFmpeg stream hash 校验。
