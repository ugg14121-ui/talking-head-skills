# 黑金图解组件

每页先写明画面要回答的问题、真实来源与单位，再确定按什么词推进。同一期可只选几个适用组件。

| 组件 | 适用语义 | 依口播推进的顺序 |
| --- | --- | --- |
| 数字对比与账本 | 前后结果、收入和成本、用量和变现 | 先旧值、后新值、再揭示差异。不同周期或口径分别标明。账本上金额与单位始终相邻。 |
| 步骤、队列与节点 | 原因、操作、输入汇入处理节点、产出或纠错 | 先输入，再按口播逐步补节点。状态变化留在原位。错误用红，修复后恢复正常。 |
| 组件库与样例 | 有多个模板、组件或能力 | 格子逐批填入，从库中提出 2–3 个实际样例。关系指人或物的连接，流向指方向，排名指先后。 |
| 内容填充与图表变化 | 选模板、填数据、比较填充前后 | 先给来源、范围、图例，再亮选中项、画条形或点线。关系／流向用明确端点。抽象效果用定性状态，实际趋势用有来源的实测值。 |
| 人群卡 | 同一办法对三类受众有不同价值 | 每说一类便展开其角色和收益，前卡留在原位并降亮度。 |
| 分工或结论金句 | 两个角色的职责，或两行结果总结 | 第一行讲完后加入第二行。黄字或下划线落在动作、结果词。留时间让两行同读。 |
| 礼盒与行动 | 已准备出可领取的清单、资料或链接 | 盒子落位 → 开盖 → 显示真实资料与领取动作。纯关注用小卡或片尾关注提示。 |

典型顺序为组件库网格填入 → 样例依次落位 → 选中模板并填内容。流程图保持底图与人物窗固定，符号和节点随当前事件更新。

## 在 HyperFrames 工程中调用

把 [graphics.css](../assets/graphics.css)、[graphics.js](../assets/graphics.js) 和 [board.jpg](../assets/board.jpg) 复制到项目的同一个素材目录。先加载 CSS、GSAP 和 graphics.js，再建立一个带 `naiba-stage` 类的图解层。图解层放在原画视频之下、底图之上。图解时把原画缩到左下角。做真人画面上的关注卡时，将独立的关注卡宿主放在原画之上、字幕之下。说话词的成片时间作为各节点的触发时间。

```html
<link rel="stylesheet" href="assets/graphics.css">
<script src="assets/gsap.min.js"></script>
<script src="assets/graphics.js"></script>
<!-- 在合成根节点中加入 -->
<div class="naiba-board"></div>
<div id="diagrams" class="naiba-stage"></div>
```

```js
// timeline 是本合成唯一的暂停 GSAP 时间轴。
NaibaGraphics.mount(document.querySelector("#diagrams"), timeline, [
  {
    kind: "steps", at: 8.4, end: 14.8, title: "软件交付",
    items: [
      { title: "确定验收条件", text: "把结果写清楚", at: 8.7 },
      { title: "跑一遍实际流程", text: "记录通过与失败", at: 10.8 },
      { title: "修复并复查", at: 12.6 },
    ],
  },
]);
```

图解为 1080 × 1920 设计。默认组件占画面中上区域，底部留真人小窗、字幕与平台界面。其他画幅应调整 CSS 和小窗。各场景按成片秒填写 `at`（入场）与 `end`（退场完成），场景之间避免重叠。各项 `at` 可省略，模块会在场景入场后依次分配。项目可编辑 DOM、数据与动画。

| kind | 字段与用途 |
| --- | --- |
| `compare` | `items: [{title, value, text, at}]`。title 可标版本或时间，value 保留单位。最多两张并排。 |
| `steps` | `items: [{title, text, at}]`。最多四步骤，按口播顺序给出。可用 `state: "error"` 或 `state: "done"` 表示错误和完成。 |
| `library` | `items: [{title, text, at}]`。顶部先铺组件格，再依次放出最多三张样例。格子为动效示意。 |
| `flow` | `items: [{title, to, text, at}]`。每行一条带方向关系，适用于输入输出、信息流向或因果链。 |
| `network` | `center` 为中心节点，`items: [{title, text, at}]` 为最多四个关系节点。用于星形关联图。 |
| `chart` | `items: [{title, value, text, at}]`，可选 `series: [数值, …]`、`trendLabel`。条长以同组数值为比例，点线按给定数值显示。value 为有限非负数字，text 可给显示单位或定制标签。 |
| `audience` | `items: [{title, text, at}]`。角色与利益排在同一页，当前卡突出，旧卡保留。 |
| `quote` | `items: [{title, text, emphasis, at}]`。title 为行首标签，text 接 emphasis 组成一行。最多两行。 |
| `gift` | `items: [{title, text, at}]`。title 写真实资料，text 写领取动作。使用关注卡时可改用 `follow`。 |
| `follow` | `items: [{title, text}]`。填写账号名和与本期相关的关注理由。若只做账号签名，可省略 text。仅在该段落挂载覆盖原画的组件宿主。 |

更复杂的多层关系网可按本期节点与实际关系扩展。图解模块提供组件结构，成片需要本期口播、证据、字幕、声音和精确的入点。现成 [短扫声](../assets/sweep.wav)、[确认声](../assets/ping.wav) 与 [轻击声](../assets/hit.wav) 是本技能生成的通用提示音，按需放入独立音轨。
