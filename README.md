# 口播剪辑

在 Codex 里剪辑中文真人口播。选一套风格，安装后把原片和剪辑要求一起发给 Codex。

| 技能 | 画面与交付 | 下载 |
| --- | --- | --- |
| [程序员奶爸剪辑（黑金版）](skills/chengxuyuan-naiba-jianji/SKILL.md) | 真人口播精剪、人物后置大字、黑金动效、操作画中画、原声字幕及可编辑工程 | [程序员奶爸 ZIP](https://github.com/ugg14121-ui/talking-head-skills/raw/refs/heads/main/chengxuyuan-naiba-jianji.zip) |
| [无限可能口播剪辑](skills/wuxian-keneng-koubo/SKILL.md) | 真人全屏与圆窗切换、炭黑图解、金色宋体重点词、中英双语字幕、3:4 抖音封面 | [无限可能 ZIP](https://github.com/ugg14121-ui/talking-head-skills/raw/refs/heads/main/wuxian-keneng-koubo.zip) |
| [优志愿口播剪辑](skills/youzhiyuan-koubo-jianji/SKILL.md) | 口播精剪、蓝白字幕、章节条、音效和 HyperFrames 工程模板 | [优志愿 ZIP](https://github.com/ugg14121-ui/talking-head-skills/raw/refs/heads/main/youzhiyuan-koubo-jianji.zip) |

## 安装到 Codex

把所需技能对应的那句话发给 Codex。

**程序员奶爸**

> 用 $skill-installer 从 ugg14121-ui/talking-head-skills 安装 skills/chengxuyuan-naiba-jianji。

**无限可能**

> 用 $skill-installer 从 ugg14121-ui/talking-head-skills 安装 skills/wuxian-keneng-koubo。

**优志愿**

> 用 $skill-installer 从 ugg14121-ui/talking-head-skills 安装 skills/youzhiyuan-koubo-jianji。

也可以下载对应的 ZIP 并解压，把包含 `SKILL.md` 的整个技能文件夹复制到 `~/.codex/skills/`。重新打开 Codex 会话后，在新对话中附上原片并调用对应技能。

## 程序员奶爸使用示例

> 用 $chengxuyuan-naiba-jianji 剪这条口播。原速，沿用黑金风格，说到「步骤如下」时插入录屏画中画，交付 MP4、SRT 和可编辑工程。

默认成片为 1080 × 1920、30 fps，随包提供中文字体、黑金组件与 HyperFrames 工程模板。依赖及 macOS 人物抠像和其他平台的透明视频导入方法见[工程说明](skills/chengxuyuan-naiba-jianji/references/project.md)。

## 无限可能使用示例

> 用 $wuxian-keneng-koubo 剪这条口播，保留原速和原声，交付竖屏 MP4、可编辑工程、双语 SRT 和抖音封面。

默认成片为 1080×1920、30 fps。需要本地中文语音识别工具、FFmpeg、Python 3、Node.js、HyperFrames 和 GSAP。详见[工程模板与数据格式](skills/wuxian-keneng-koubo/references/template.md)。

无限可能成片必须包含真人全屏转右上圆窗、炭黑底图解、金色宋体重点标题和全程中英双语字幕。首次制作前检查 Node.js 22 或更新版本，并运行 `npx hyperframes doctor`。缺少依赖或字体时，按模板说明安装后复查。

- [封面脚本](skills/wuxian-keneng-koubo/references/cover.md)使用 macOS Vision、Swift、Pillow 与 NumPy。其他系统可使用本地抠图和排版工具。
- [音效提取脚本](skills/wuxian-keneng-koubo/references/audio.md)需 NumPy 和 SciPy，只适用于指定版本的参考片。无限可能技能包不含参考视频或原声音效。没有可用授权时，可选用自制或已获许可的音效。

优志愿的工具和字体要求见[优志愿工程说明](skills/youzhiyuan-koubo-jianji/references/project.md)。
