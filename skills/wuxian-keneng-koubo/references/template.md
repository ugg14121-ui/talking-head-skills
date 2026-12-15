# HyperFrames 模板

[项目生成脚本](../scripts/build_project.py) 使用项目本地媒体与时间轴，生成可直接编辑的 HTML、CSS、GSAP 时间轴和 SRT。模板提供全屏变圆窗、字幕硬切、金色标题、证据窗、横向关系图和台阶式流程。复杂图解可在生成的工程中继续改布局、节点和动画。

## 依赖安装与检查

首次制作前检查渲染环境。HyperFrames 需要 Node.js 22 或更新版本及 FFmpeg。

```bash
node --version
npx hyperframes doctor
```

`npx hyperframes doctor` 会报告 Node.js、HyperFrames、FFmpeg、FFprobe 和浏览器状态。首次运行时，npm 可能提示取得 HyperFrames CLI，按提示继续。Node.js 不足时，从 [Node.js 官网](https://nodejs.org/)安装 22 或更新版本。macOS 缺少 FFmpeg 时可运行 `brew install ffmpeg`；Windows 和 Linux 使用各自的包管理器或 FFmpeg 官方下载渠道。安装后重新运行 `npx hyperframes doctor`。

GSAP 随 HyperFrames CLI 提供，不需要单独安装。项目生成时从 HyperFrames 包内的 `dist/vendor/npm/gsap@*/dist/gsap.min.js` 传给 `build_project.py --gsap`。如果找不到该文件，先重新运行 `npx hyperframes doctor`，再按诊断结果更新或修复 CLI。

为了让不同电脑使用接近的字体，安装 Noto Sans SC、Noto Serif SC 和 Allura 字体。可以从 [Google Fonts](https://fonts.google.com/)获取并按操作系统的字体安装步骤安装。技能模板优先使用这三款字体，并保留系统字体作为后备。生成后抽帧检查金色宋体标题、字幕和英文手写体是否正确显示；缺字或回退字体明显时，先安装缺少的字体再渲染。

如果检查发现缺项，先告诉使用者缺少的依赖和对应安装方式。使用者安装或确认安装后重新检查，确认通过再开始渲染。

## 准备

- 剪后的画面为 1080×1920、30 fps。单独导出与底片起点和时长一致的 WAV 人声。把这两份文件、挑选的参考素材和待用音效放到工程内，例如 `assets/speaker.mp4` 和 `assets/voice.wav`。
- `duration` 以画面帧数除以 30，所有时间是成片秒数。节点和媒体在当前场景内按重音入场。只使用一个场景时也可以从真人开场后再进入。
- 项目会复制 GSAP 和炭黑背景纹理到工程内，渲染时不需要 CDN 请求。系统依赖的安装方法见上文。
- 默认从系统字体读取 Noto Sans SC、Noto Serif SC 和 Allura。跨机器迁移时在目标机器安装这些字体，并检查渲染结果。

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

`face_center` 在全屏画面的像素坐标系内，面部偏移大时先改取景再抽查所有圆窗区域。每组字幕、标题和场景内部均按时间排序，同一组内的项目不重叠。至少一处场景须在片头两秒后开始，并包含两个或更多节点，以显示真人缩入圆窗及炭黑底图解。`titles` 至少提供一项金色宋体重点标题。每条 `captions` 都必须提供与中文逐句对应的 `en` 字段。`titles.position` 可用 `center` 或 `left`，`scenes.layout` 可用 `chain` 或 `steps`。场景可用最多三个节点，节点可有 `image` 和 `en`。省略 `media` 只呈现图解。外部视频用 `kind: "video"`，`source_start` 指定源秒数，准备覆盖 `at` 至场景结束的本地片段。模板会静音播放。省略 `effects` 时仅播放人声。

```bash
python3 /path/to/skill/scripts/build_project.py plan.json /path/to/project --gsap /path/to/gsap.min.js
cd /path/to/project
npx hyperframes lint
npx hyperframes check
npx hyperframes snapshot --at 0,2.7,5.7,11.9
npx hyperframes render --fps 30 --quality high -o ../成片.mp4
```

生成脚本用于初始化。之后可直接在工程中编辑。验收抽帧使用本片真实剪点、动效和素材时间。保留剪点、字幕、素材表、工程媒体和 MP4。若只修音效，从已有的成片复制视频流再混入新音轨，可节省重渲染时间。
