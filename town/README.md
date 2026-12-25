# 教皇的一天 · 单角色小镇

> 先让一个小人，真实地活一天。

![教皇的一天 · 19:00 的小聚](preview.png)

这是一个**只有教皇一个人**的小镇 Demo。打开 [index.html](index.html) 就能看到他从 06:00 醒来、17:00 巡唱、19:00 小聚，到 22:00 熄灯的一天。

没有服务器依赖，也没有外部字体或图片请求：用浏览器直接打开即可；也可以从仓库根目录起一个本地服务器：

```bash
python3 -m http.server 8000
# http://localhost:8000/town/
```

## 页面上有什么

- **小镇地图**：教皇的家、喷泉广场、老橡树、礼拜堂、小池塘，以及一条从家出发、终点在喷泉的巡唱路线。
- **时间播放**：自动播放，支持 `1× / 2× / 4×`、暂停、拖动时间轴。巡唱和小聚会自动放慢，夜里快进；巡唱时边走边唱/弹，不暂停脚步。
- **一天的行程**：点任意时段，直接跳到那一段。
- **此刻**：当前状态、旁白、心事、所在地点。
- **今日片段**：会在发生时出现的事件记录。
- **今日数值**：按设定 v0.1 的普通日结算——精力、心情、健康、名誉、财富，以及归属、食物、睡眠、舒适。
- **日终结算**：看每一项数值从「清晨」到「日终」的变化和计算公式；可下载 [day.json](day.json)。
- **角色动画**：复用 [animations/pope.html](../animations/pope.html) 的 SVG 动作（走路 / 唱歌 / 弹琴 / 讲话 / 提灯 / 歌本）。

时间轴支持一个方便截图的参数，例如 `index.html?t=660&play=0` 会停在 17:00。

## 这一天的口径

这是根据 [教皇角色数值与交互设定 v0.1](../docs/教皇角色数值与交互设定_v0.1.md) 搭出的**普通日**规则 Demo，不是完整的 30 天模拟器。「日终结算」弹窗会把这些前提写出来：

- 没有人生礼仪、访客或治疗；
- 每天巡唱结束后在喷泉旁小聚，`N=3`，其中有一位新面孔；
- 巡唱时遇到一位镇民，当天至少唱了一首歌；
- 心情的随机项按 `0` 计；
- 晚餐算在当天三餐里；
- 按 v0.1 做一次日终结算（健康每日 −0.7、四个需求衰减/恢复、精力、心情、名誉）。

结果：健康 59.3 · 精力 85 · 心情 65 · 名誉 72 · 财富 30；需求 归属 38 / 食物 100 / 睡眠 100 / 舒适 54。

## 巡唱路线

- 17:00 从家出发，沿地图上的 `#walkRoute` 走主线四圈，最后走到喷泉；19:00 在喷泉小聚，21:00 回家。
- `WALK_LOOP` 是闭合主线，`FOUNTAIN` 是最后一段的终点；地图折线和逐分钟位置的坐标必须一致。
- 换地图时改 [../scripts/simulate_pope_day.py](../scripts/simulate_pope_day.py) 的 `HOME`、`FOUNTAIN`、`WALK_LOOP` 与 [index.html](index.html) 的 `#walkRoute`，再运行生成脚本；`validate_route_in_map()` 会校验路线与地图是否重合。


## 文件结构

| 文件 | 作用 |
| --- | --- |
| [index.html](index.html) | 页面结构 + 手写的小镇 SVG 插画 |
| [town.css](town.css) | 页面样式、光照/夜晚、角色气泡、响应式布局 |
| [app.js](app.js) | 回放时间轴、状态/数值/DOM 渲染、弹窗和交互 |
| [day.json](day.json) / [day.js](day.js) | 生成的一天：逐分钟帧、旁白、时刻、结算（同一份数据） |
| [pope.css](pope.css) | 从动画预览页抽出的角色动作 CSS；角色 SVG 直接内联在 `index.html` 里 |
| [preview.png](preview.png) | 页面在 19:00 的预览截图 |
| [../scripts/simulate_pope_day.py](../scripts/simulate_pope_day.py) | 生成 `day.json` / `day.js`，并校验数值与地图路线 |
| [../scripts/build_pope_assets.py](../scripts/build_pope_assets.py) | 从 `animations/pope.html` 同步角色 SVG（内联进 `index.html`）和 `pope.css` |

## 重新生成

改完数值规则或时间表后：

```bash
python3 scripts/simulate_pope_day.py
```

脚本会校验逐分钟帧、数值口径，以及 `index.html` 里的 `#walkRoute` 折线是否和逐分钟位置的巡唱路线一致。

改完 `animations/pope.html` 后：

```bash
python3 scripts/build_pope_assets.py
```

`day.json` 的最小结构：

```jsonc
{
  "frames": [           // 0..1440，1 帧 = 1 游戏分钟（06:00 → 次日 06:00）
    {"m": 660, "x": 38.5, "y": 72, "state": "walk", "anim": "walk", "prop": "none", "beat": 13}
  ],
  "beats": [            // 醒来 / 巡唱 / 小聚……每一段的旁白、心事、地点
    {"start": 660, "end": 780, "title": "每日巡唱", "state": "walk", "summary": "…"}
  ],
  "schedule": [         // 页面下方的 9 个可点击时段
    {"start": 660, "clock": "17:00", "title": "每日巡唱", "state": "walk"}
  ],
  "moments": [          // 今日片段
    {"m": 780, "clock": "19:00", "text": "三位镇民来小聚，晚餐也端上桌。"}
  ],
  "report": { … }      // 清晨 → 日终的数值与公式说明
}
```

## 还没做 / 下一步

- 现在只有教皇一个角色。小聚的 `N=3` 是固定前提，还没有真正的居民和资源交换。
- 现在只模拟一个普通日；人生礼仪、治疗、多日缺席等分支尚未接入界面。
- 目前是**规则驱动的预计算回放**，没有 LLM 决策；后面可以把 `beats` / `frames` 的生成换成「感知 → 检索 → 计划 → 反思」的 generative agent 循环。
- 角色素材是半身像，所以在地图上是一个半身纸片人，而不是完整的行走立绘。
