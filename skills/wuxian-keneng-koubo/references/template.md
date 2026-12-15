# HyperFrames 模板

[项目生成脚本](../scripts/build_project.py) 使用项目本地媒体与时间轴，生成可直接编辑的 HTML、CSS、GSAP 时间轴和 SRT。模板提供全屏变圆窗、字幕硬切、金色标题、证据窗、横向关系图和台阶式流程。复杂图解可在生成的工程中继续改布局、节点和动画。

## 准备

- 剪后的画面为 1080×1920、30 fps。单独导出与底片起点和时长一致的 WAV 人声。把这两份文件、挑选的参考素材和待用音效放到工程内，例如 `assets/speaker.mp4` 和 `assets/voice.wav`。
- `duration` 以画面帧数除以 30，所有时间是成片秒数。节点和媒体在当前场景内按重音入场。只使用一个场景时也可以从真人开场后再进入。
- 需要本地 HyperFrames、FFmpeg 和 GSAP。可从本机 HyperFrames 安装包的 `dist/vendor/npm/gsap@*/dist/gsap.min.js` 找到 GSAP 构建。项目会复制这个文件，渲染时没有 CDN 请求。
- 默认从系统字体读取中文黑体、宋体及英文手写体。若缺字、字体样式偏差或需在不同机器渲染，用本项目所需文字的 Noto Sans SC、Noto Serif SC 和 Allura 字体文件替换 CSS 字体源，随工程保存许可。

## 数据格式

```json
{
  "title": "客户初版怎么上线",
  "duration": 12,
  "video": "assets/speaker.mp4",
  "voice": "assets/voice.wav",
  "face_center": [544, 906],
  "circle_scale": 0.56,
  "captions": [
    {"start": 0, "end": 2, "zh": "客户做出了初版", "en": "The client built a first draft"}
  ],
  "titles": [
    {"start": 0.4, "end": 2.3, "zh": "需求变了", "en": "The work has changed", "position": "center"}
  ],
  "scenes": [
    {
      "start": 2.5, "end": 12,
      "layout": "chain", "title": "交付路径", "en": "The handoff",
      "nodes": [
        {"at": 3.35, "label": "客户初版"},
        {"at": 5.3, "label": "修 Bug", "en": "Debug"},
        {"at": 8.3, "label": "上线"}
      ],
      "media": {
        "kind": "image", "file": "assets/product.png", "at": 3.15,
        "credit": "官方文档示例"
      }
    }
  ],
  "effects": [
    {"at": 2.52, "duration": 0.41, "file": "assets/reference-whoosh.wav", "volume": 0.8}
  ]
}
```

`face_center` 在全屏画面的像素坐标系内，面部偏移大时先改取景再抽查所有圆窗区域。每组字幕、标题和场景内部均按时间排序，同一组内的项目不重叠。`titles.position` 可用 `center` 或 `left`，`scenes.layout` 可用 `chain` 或 `steps`。场景可用最多三个节点，节点可有 `image` 和 `en`。省略 `media` 只呈现图解。外部视频用 `kind: "video"`，`source_start` 指定源秒数，准备覆盖 `at` 至场景结束的本地片段。模板会静音播放。省略 `effects` 时仅播放人声，省略 `en` 时保留中文字幕单行。

```bash
python3 /path/to/skill/scripts/build_project.py plan.json /path/to/project --gsap /path/to/gsap.min.js
cd /path/to/project
npx hyperframes lint
npx hyperframes check
npx hyperframes snapshot --at 0,2.7,5.7,11.9
npx hyperframes render --fps 30 --quality high -o ../成片.mp4
```

生成脚本用于初始化。之后可直接在工程中编辑。验收抽帧使用本片真实剪点、动效和素材时间。保留剪点、字幕、素材表、工程媒体和 MP4。若只修音效，从已有的成片复制视频流再混入新音轨，可节省重渲染时间。
