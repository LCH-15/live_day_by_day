#!/usr/bin/env python3
"""把「教皇」的一个普通日跑成可回放的数据。

这个脚本只做一件事：按照 docs/教皇角色数值与交互设定_v0.1.md 的日程，
在 06:00 → 次日 06:00 之间，为教皇生成逐分钟的位置、状态、动作和旁白。

它不是完整的 30 天数值模拟器。为了先看清「一个人的一天」，这里固定了
一个普通日：没有人生礼仪、没有访客、没有治疗，晚上来了
3 位镇民（其中有新面孔），巡唱时遇到了镇民，并且至少唱了一首歌。

用法：
    python3 scripts/simulate_pope_day.py
    # 生成 town/day.json 和 town/day.js
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "town"
SEED = 20231224

# 坐标以地图宽、高的百分比表示。地图绘制在 town/index.html 内，
# 这里的坐标和地图上的家、喷泉、老橡树、礼拜堂一一对应。
HOME_BEDROOM = (38.5, 68.5)
HOME = (38.5, 72.0)
OAK = (65.7, 69.5)
CHAPEL = (78.0, 48.0)
FOUNTAIN = (50.0, 57.0)

# 17:00–19:00 的巡唱路线：从家门口出发，绕过喷泉广场，
# 走到礼拜堂前的坡道，再从街角绕回家门口，最后走到喷泉。
WALK_LOOP = [
    HOME,
    (42.0, 65.0),
    (47.0, 59.0),
    (48.0, 53.0),
    (53.0, 50.0),
    (60.0, 50.5),
    (66.0, 50.0),
    (70.0, 52.0),
    (74.0, 55.5),
    (79.0, 56.0),
    (81.0, 60.0),
    (77.0, 63.5),
    (72.0, 66.5),
    (69.0, 74.5),
    (63.0, 75.0),
    (55.0, 75.0),
    (48.0, 74.5),
    (42.0, 73.5),
    HOME,
]

WALK_ROUTE = WALK_LOOP + [FOUNTAIN]

# 家 → 老橡树 的短路（在下方道路上走）。
ROAD_TO_OAK = [
    HOME,
    (47.0, 73.0),
    (56.0, 73.3),
    (63.0, 73.0),
    (67.5, 71.0),
    OAK,
]


@dataclass(frozen=True)
class Beat:
    start: int
    end: int
    title: str
    state: str
    place: str
    summary: str
    thought: str = ""
    bubble: str = ""
    anim: str = "idle"
    prop: str = "none"
    kind: str = "beat"
    anchor: Optional[tuple[float, float]] = None

    @property
    def label(self) -> str:
        return self.title


def beat(start: int, end: int, title: str, state: str, place: str,
         summary: str, **kwargs) -> Beat:
    return Beat(start, end, title, state, place, summary, **kwargs)


# 时间是「从 06:00 起经过的分钟」。1440 = 次日 06:00。
BEATS = [
    beat(0, 30, "醒来", "idle", "家 · 卧室",
         "天色刚亮，梦里的歌声还没散。",
         thought="她又来梦里，教孩子们唱歌了。", bubble="……",
         anchor=HOME_BEDROOM),
    beat(30, 35, "下楼", "idle", "家",
         "围着旧围巾下楼，把炉门打开。",
         thought="先把炉火生起来。", anim="walk", kind="move",
         anchor=HOME),
    beat(35, 120, "炉火与早餐", "idle", "家",
         "生火、煮水、烤面包。吃完早餐，把屋子收拾好。",
         thought="今天也会有人来坐一会。", bubble="早。",
         anchor=HOME),
    beat(120, 210, "在家准备", "idle", "家",
         "把椅子摆好，添柴，准备接待来客。",
         thought="今天也会有人需要一杯热的。",
         anchor=HOME),
    beat(210, 270, "写歌", "idle", "家",
         "把昨夜想到的四行副歌写进歌本。",
         thought="这一句，也许能留在黄昏里。", prop="book",
         anchor=HOME),
    beat(270, 300, "擦桌、摆椅", "idle", "家",
         "把桌子擦干净，把门口的椅子摆正。",
         thought="椅子还空着。",
         anchor=HOME),
    beat(300, 360, "午餐", "rest", "家 · 窗前",
         "一碗热汤，一块面包。",
         thought="慢慢吃。",
         anchor=HOME),
    beat(360, 410, "午睡", "rest", "家 · 窗前",
         "坐在窗边打一会盹。",
         thought="像她唱过的那段摇篮曲。", bubble="…",
         anchor=HOME),
    beat(410, 420, "去老橡树", "solitude", "老橡树",
         "披上大衣，往镇尾的老橡树走。",
         thought="风把云推得很快。", anim="walk", kind="move",
         anchor=OAK),
    beat(420, 540, "橡树下写歌", "solitude", "老橡树",
         "带着歌本来到老橡树下，改了几行词。",
         thought="风把纸翻到了下一句。", prop="book",
         anchor=OAK),
    beat(540, 590, "整理歌本", "solitude", "老橡树",
         "把旧歌一页页翻过去，挑出今晚要唱的那一首。",
         thought="有些歌，只有我还记得。", prop="book",
         anchor=OAK),
    beat(590, 600, "回家", "prepare", "家",
         "收好歌本，回家准备巡唱。",
         thought="今晚把哪一首放在最后？", anim="walk", kind="move",
         anchor=HOME),
    beat(600, 660, "准备巡唱", "prepare", "家",
         "调弦，系紧大衣，把灯点亮。",
         thought="今晚把哪一首放在最后？",
         anchor=HOME),
    beat(660, 780, "每日巡唱", "walk", "小镇",
         "从家门口出发，沿地图路线绕过喷泉，唱给风、喷泉和窗里的人听。",
         thought="唱吧。今天的风很好。",
         anim="walk", anchor=HOME),
    beat(780, 840, "巡唱后小聚", "gather", "喷泉",
         "三位镇民来了。大家围着喷泉坐下，聊天，听他们讲今天的事。",
         thought="让我们一起举杯——明天又是新的一天。",
         bubble="让我们一起举杯，明天又是新的一天。",
         anim="talk", prop="book", anchor=FOUNTAIN),
    beat(840, 900, "小聚", "gather", "喷泉",
         "夜色落在水面上，旧故事又被说了一遍。",
         thought="人群中有时比独处更安静。", bubble="……",
         anim="talk", prop="book", anchor=FOUNTAIN),
    beat(900, 950, "回家", "idle", "家",
         "小聚散了。他沿着来时的路走回家。",
         thought="今天也这样过去了。",
         anim="walk", kind="move", anchor=HOME),
    beat(950, 960, "上楼", "idle", "家 · 卧室",
         "关好门，上楼，把灯灭了。",
         thought="今天也这样过去了。", anim="walk", kind="move",
         anchor=HOME_BEDROOM),
    beat(960, 1440, "睡眠", "sleep", "家 · 卧室",
         "灯灭了。小镇安静下来。",
         thought="晚安，Lyon。",
         anchor=HOME_BEDROOM),
]



def schedule_blocks() -> list[dict]:
    """给页面下方「一天的行程」用的 9 个时间段，对齐 v0.1 的日程表。"""
    return [
        {"start": 0, "clock": "06:00", "title": "起床 · 早餐", "state": "idle"},
        {"start": 120, "clock": "08:00", "title": "在家 · 写歌", "state": "idle"},
        {"start": 300, "clock": "11:00", "title": "午餐 · 午睡", "state": "rest"},
        {"start": 420, "clock": "13:00", "title": "独处 · 写歌", "state": "solitude"},
        {"start": 600, "clock": "16:00", "title": "准备巡唱", "state": "prepare"},
        {"start": 660, "clock": "17:00", "title": "每日巡唱", "state": "walk"},
        {"start": 780, "clock": "19:00", "title": "巡唱后小聚", "state": "gather"},
        {"start": 900, "clock": "21:00", "title": "回家 · 洗漱", "state": "idle"},
        {"start": 960, "clock": "22:00", "title": "睡眠", "state": "sleep"},
    ]


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def point_on_polyline(points: list[tuple[float, float]], t: float) -> tuple[float, float]:
    """按路径长度在折线上取点，t ∈ [0, 1]。"""
    lengths = [0.0]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        lengths.append(lengths[-1] + ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5)
    target = max(0.0, min(1.0, t)) * lengths[-1]
    for i in range(len(points) - 1):
        if lengths[i + 1] >= target:
            seg = lengths[i + 1] - lengths[i]
            ratio = 0 if seg == 0 else (target - lengths[i]) / seg
            return (
                round(lerp(points[i][0], points[i + 1][0], ratio), 2),
                round(lerp(points[i][1], points[i + 1][1], ratio), 2),
            )
    return points[-1]


def resample(points: list[tuple[float, float]], n: int) -> list[tuple[float, float]]:
    """把折线重采样成 n+1 个点（含起点和终点）。"""
    return [point_on_polyline(points, i / n) for i in range(n + 1)]


def repeat_loop(points: list[tuple[float, float]], loops: int) -> list[tuple[float, float]]:
    """把闭合路线重复几遍，好让慢走的巡唱覆盖两个小时。"""
    out: list[tuple[float, float]] = []
    for _ in range(loops):
        out.extend(points if not out else points[1:])
    return out


def make_walk_plan(rng: random.Random, total: int = 120) -> list[dict]:
    """安排 17:00–19:00 的“边走边唱/弹”动作切换。

    对应动画触发逻辑：走 6–10 分钟，随机把可见动作切成 sing / guitar 3–5 分钟；
    演出时位置继续沿路线前进，不停下。若整段都没有 sing，把最后一次改成 sing，
    保证“每天至少一首”。
    """
    cursor = 0
    plan: list[dict] = []
    while True:
        gap = rng.randint(6, 10)
        dur = rng.randint(3, 5)
        if cursor + gap + dur > total - 4:
            break
        cursor += gap
        plan.append({
            "start": cursor,
            "end": cursor + dur,
            "action": rng.choice(["sing", "guitar"]),
        })
        cursor += dur
    if not any(p["action"] == "sing" for p in plan):
        if plan:
            plan[-1]["action"] = "sing"
        else:
            plan.append({"start": total - 5, "end": total - 1, "action": "sing"})
    return plan


def performance_at(plan: list[dict], minute: int) -> Optional[dict]:
    for p in plan:
        if p["start"] <= minute < p["end"]:
            return p
    return None


def build_frames(rng: random.Random) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """生成 0..1440 每分钟的关键帧。"""
    frames: list[dict] = []
    # 先填每段的静止位置。
    anchors = []
    for b in BEATS:
        if b.anchor is None:
            raise ValueError(f"missing anchor: {b.title}")
        anchors.append(b.anchor)

    def beat_index_at(m: int) -> int:
        for i, b in enumerate(BEATS):
            if b.start <= m < b.end:
                return i
        return len(BEATS) - 1

    # 17:00–19:00 的踏歌路线：位置始终匀速前进；sing / guitar 只是把可见动作
    # 从走路切换成唱/弹，不再原地停下，也不会因此少走路。
    walk_plan = make_walk_plan(rng)
    walk_start, walk_end = 660, 780
    path = resample(repeat_loop(WALK_LOOP, 4) + [FOUNTAIN], walk_end - walk_start)
    walk_positions: dict[int, tuple[float, float]] = {
        minute: path[minute - walk_start]
        for minute in range(walk_start, walk_end)
    }

    for m in range(0, 1441):
        i = beat_index_at(m)
        b = BEATS[i]
        state = b.state
        anim = b.anim
        prop = b.prop
        x, y = b.anchor or HOME

        # 过渡段：在整段里从上一段位置走到下一段位置。
        if b.kind == "move":
            prev_anchor = anchors[i - 1]
            frac = (m - b.start) / max(1, (b.end - b.start))
            if anchors[i] == OAK:
                pts = ROAD_TO_OAK
            elif prev_anchor == OAK:
                pts = list(reversed(ROAD_TO_OAK))
            else:
                pts = [prev_anchor, anchors[i]]
            x, y = point_on_polyline(pts, frac)

        # 巡唱：位置始终沿路线前进，只把动作叠成 sing/guitar。
        if b.state == "walk":
            x, y = walk_positions.get(m, (x, y))
            perf = performance_at(walk_plan, m - walk_start)
            if perf:
                anim = perf["action"]
                prop = "none"
            else:
                anim = "walk"
                prop = "lantern" if m >= 720 else "none"  # 18:00 后提灯
        elif m == 1440:
            # 次日 06:00：让画面停在「该醒了」的那一刻
            anim, prop = "idle", "none"

        frames.append({
            "m": m,
            "x": x,
            "y": y,
            "state": state,
            "anim": anim,
            "prop": prop,
            "beat": i,
        })

    moments = build_moments(walk_plan)
    beats_json = []
    for b in BEATS:
        beats_json.append({
            "start": b.start,
            "end": b.end,
            "title": b.label,
            "state": b.state,
            "place": b.place,
            "summary": b.summary,
            "thought": b.thought,
            "bubble": b.bubble,
            "anim": b.anim,
            "prop": b.prop,
            "kind": b.kind,
        })
    return frames, beats_json, moments, walk_plan


def clock(m: int) -> str:
    total = (360 + m) % 1440
    day = 1 if m < 1080 else 2
    return f"第{day}天 {total // 60:02d}:{total % 60:02d}"


def hhmm(m: int) -> str:
    total = (360 + m) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def build_moments(plan: list[dict]) -> list[dict]:
    moments = [
        {"m": 0, "clock": "06:00", "text": "从梦里醒来。"},
        {"m": 35, "clock": "06:35", "text": "炉火生起，吃早餐。"},
        {"m": 120, "clock": "08:00", "text": "把屋子收拾好，准备接待来客。"},
        {"m": 210, "clock": "09:30", "text": "把副歌写进歌本。"},
        {"m": 300, "clock": "11:00", "text": "午餐。"},
        {"m": 360, "clock": "12:00", "text": "午睡。"},
        {"m": 420, "clock": "13:00", "text": "到老橡树下。"},
        {"m": 600, "clock": "16:00", "text": "回家，准备巡唱。"},
        {"m": 660, "clock": "17:00", "text": "从家门口出发。"},
    ]
    # 首唱
    first_sing = next((p for p in plan if p["action"] == "sing"), None)
    if first_sing:
        moments.append({
            "m": 660 + first_sing["start"],
            "clock": hhmm(660 + first_sing["start"]),
            "text": "唱起今天的第一首歌。",
        })
    moments.append({"m": 690, "clock": "17:30", "text": "路上遇见一位镇民，朝他点了点头。"})
    moments.append({"m": 720, "clock": "18:00", "text": "天暗下来，提上灯继续走。"})
    moments.append({"m": 780, "clock": "19:00", "text": "三位镇民来到喷泉旁，小聚聊天。"})
    moments.append({"m": 900, "clock": "21:00", "text": "小聚散了，走回家。"})
    moments.append({"m": 960, "clock": "22:00", "text": "熄灯，睡了。"})
    moments.append({"m": 1440, "clock": "次日 06:00", "text": "新的一天。"})
    return sorted(moments, key=lambda x: x["m"])


def clamp100(value: float) -> float:
    return max(0.0, min(100.0, value))


def build_report() -> dict:
    """按 v0.1 的日终口径，把一个普通日的账算出来。

    这里固定了展示用的前提：小聚 N=3，其中有一位新面孔；巡唱遇到镇民；
    至少唱了一首歌；无仪式、无访客、无治疗；心情随机项为 0。
    这些前提不是隐藏的，它们会同时出现在报告和页面的「这一天的前提」里。
    """
    before = {
        "hp": 60, "energy": 70, "mood": 60, "reputation": 70, "wealth": 30,
        "belonging": 40, "food": 70, "sleep": 70, "comfort": 50,
    }
    attendees = 3
    new_face = True
    met_resident = True
    sang = True
    mood_random = 0

    # 每天开始：HP 衰减。没有精力 <10 或低需求造成的额外扣血。
    after_hp = clamp100(before["hp"] - 0.7)

    # 需求：先衰减，再按当天事件恢复（同一事件只取一次）。
    belonging_parts = [("−10 衰减", -10), ("+6 小聚", 6), ("+2 路上相遇", 2)]
    food_parts = [("−25 衰减", -25), ("+20 早餐", 20), ("+20 午餐", 20), ("+20 晚餐", 20)]
    sleep_parts = [("−20 衰减", -20), ("+40 夜眠", 40), ("+15 午睡", 15)]
    comfort_parts = [("−10 衰减", -10), ("+10 在家休息", 10), ("+4 小聚", 4)]

    def total(parts: list[tuple[str, int]]) -> int:
        return sum(value for _, value in parts)

    after_needs = {
        "belonging": clamp100(before["belonging"] + total(belonging_parts)),
        "food": clamp100(before["food"] + total(food_parts)),
        "sleep": clamp100(before["sleep"] + total(sleep_parts)),
        "comfort": clamp100(before["comfort"] + total(comfort_parts)),
    }

    # 精力：+30 夜眠（睡眠恢复后 ≥ 50）+10 午睡 −15 巡唱 −10 小聚。
    energy_parts = [("+30 夜眠", 30), ("+10 午睡", 10), ("−15 巡唱", -15), ("−10 小聚", -10)]
    after_energy = clamp100(before["energy"] + sum(v for _, v in energy_parts))

    # 心情。
    mood_parts: list[tuple[str, int]] = []
    if sang:
        mood_parts.append(("+2 唱歌", 2))
    mood_parts.append(("+2 小聚", 2) if attendees >= 3 else ("−2 小聚冷清", -2))
    if met_resident:
        mood_parts.append(("+1 遇到镇民", 1))
    if after_needs["belonging"] < 20:
        mood_parts.append(("−8 归属低", -8))
    if after_needs["food"] < 20:
        mood_parts.append(("−2 食物低", -2))
    if after_needs["sleep"] < 20:
        mood_parts.append(("−3 睡眠低", -3))
    if after_needs["comfort"] < 20:
        mood_parts.append(("−2 舒适低", -2))
    mood_parts.append((f"{mood_random:+d} 随机波动" if mood_random else "0 随机波动", mood_random))
    after_mood = clamp100(before["mood"] + sum(v for _, v in mood_parts))

    # 名誉：有效小聚 N≥3，有聊天，且有新面孔。
    reputation_gain = 0
    if attendees >= 3:
        base = 2 * min(1, 3 / attendees)
        factor = 1.0 if new_face else 0.5
        reputation_gain = round(base * factor)
    after_reputation = clamp100(before["reputation"] + reputation_gain)

    after = {
        "hp": round(after_hp, 1),
        "energy": after_energy,
        "mood": after_mood,
        "reputation": after_reputation,
        "wealth": before["wealth"],
        "belonging": after_needs["belonging"],
        "food": after_needs["food"],
        "sleep": after_needs["sleep"],
        "comfort": after_needs["comfort"],
    }

    def join_parts(parts: list[tuple[str, int]]) -> str:
        return " · ".join(label for label, _ in parts)

    lines = [
        {"key": "hp", "label": "健康", "before": 60, "after": after["hp"],
         "note": "−0.7 · 每日衰减"},
        {"key": "energy", "label": "精力", "before": 70, "after": after["energy"],
         "note": join_parts(energy_parts)},
        {"key": "mood", "label": "心情", "before": 60, "after": after["mood"],
         "note": join_parts(mood_parts)},
        {"key": "reputation", "label": "名誉", "before": 70, "after": after["reputation"],
         "note": f"有效小聚 +{reputation_gain}（有新面孔）" if reputation_gain else "无变化"},
        {"key": "wealth", "label": "财富", "before": 30, "after": after["wealth"],
         "note": "无治疗 · ±0"},
    ]
    needs = [
        {"key": "belonging", "label": "归属", "before": 40, "after": after["belonging"],
         "note": join_parts(belonging_parts)},
        {"key": "food", "label": "食物", "before": 70, "after": after["food"],
         "note": join_parts(food_parts)},
        {"key": "sleep", "label": "睡眠", "before": 70, "after": after["sleep"],
         "note": join_parts(sleep_parts)},
        {"key": "comfort", "label": "舒适", "before": 50, "after": after["comfort"],
         "note": join_parts(comfort_parts)},
    ]
    return {
        "title": "一个普通的冬日",
        "lead": "今天没有仪式，没有访客，也没有人受伤。巡唱结束后，大家会像往常一样到喷泉边坐一会儿。",
        "before": before,
        "after": after,
        "lines": lines,
        "needs": needs,
        "assumptions": [
            "普通日：无人生礼仪、无拜访、无治疗",
            "小聚 N=3，其中有一位新面孔；巡唱时遇到了镇民",
            "今天至少唱了一首歌；心情的随机项按 0 计",
            "晚餐算在当天三餐里",
            "按 v0.1 做一次日终结算；不是完整 30 天模拟",
        ],
        "footnote": "演示口径：只展示值从哪里来、又到哪里去。完整规则以 docs/教皇角色数值与交互设定_v0.1.md 为准。",
    }

def build() -> dict:
    rng = random.Random(SEED)
    frames, beats, moments, walk_plan = build_frames(rng)
    day = {
        "schema": "live-day-by-day/day/0.1",
        "title": "教皇的一天",
        "subtitle": "先让一个小人，真实地活一天。",
        "character": {
            "id": "P01",
            "name": "教皇",
            "full_name": "Lyon",
            "role": "居民",
            "quote": "让我们一起举杯，明天又是新的一天。",
            "bio": "镇上最有声望的长者。穿一件黑色旧大衣，住在一间固定的屋子里。每个傍晚，他在夕阳里唱歌，讲小镇古老的故事。",
        },
        "day": {
            "index": 1,
            "kind": "普通日",
            "start_clock": "06:00",
            "end_clock": "次日 06:00",
            "duration_minutes": 1440,
            "minutes_per_day": 1440,
        },
        "frames": frames,
        "beats": beats,
        "schedule": schedule_blocks(),
        "moments": moments,
        "map": {
            "units": "percent",
            "home": {"x": HOME[0], "y": HOME[1]},
            "fountain": {"x": FOUNTAIN[0], "y": FOUNTAIN[1]},
            "walk_loops": 4,
            "walk_route": [[x, y] for x, y in WALK_ROUTE],
        },
        "walk": {
            "start": 660,
            "end": 780,
            "performances": [
                {
                    "start": 660 + p["start"],
                    "end": 660 + p["end"],
                    "action": p["action"],
                }
                for p in walk_plan
            ],
            "sing_count": sum(1 for p in walk_plan if p["action"] == "sing"),
            "guitar_count": sum(1 for p in walk_plan if p["action"] == "guitar"),
        },
        "report": build_report(),
        "rules": {
            "step": "1 帧 = 1 游戏分钟",
            "animation": "anim.action / anim.prop 与 docs 的动画触发逻辑对应",
            "states": "idle / rest / solitude / prepare / walk / gather / sleep",
            "source": "docs/教皇角色数值与交互设定_v0.1.md",
        },
    }
    return day


def validate(day: dict) -> None:
    frames = day["frames"]
    assert len(frames) == 1441, len(frames)
    assert frames[0]["m"] == 0 and frames[-1]["m"] == 1440
    assert all(frames[i]["m"] == i for i in range(len(frames)))
    assert all(0 <= f["x"] <= 100 and 0 <= f["y"] <= 100 for f in frames)
    assert all(f["anim"] in {"idle", "walk", "sing", "guitar", "talk"} for f in frames)
    assert all(f["prop"] in {"none", "book", "lantern"} for f in frames)
    assert any(f["anim"] == "sing" for f in frames)
    # 巡唱时哪怕正在唱歌/弹琴，位置也不能停住
    walk_pos = [(f["x"], f["y"]) for f in frames[660:780]]
    assert all(a != b for a, b in zip(walk_pos, walk_pos[1:])), "walk should never pause"
    assert any(f["anim"] == "guitar" for f in frames)
    assert any(f["prop"] == "lantern" for f in frames)
    # 17:00–19:00 整段都在巡唱，并且 19:00 到达喷泉
    assert all(f["state"] == "walk" for f in frames[660:780])
    assert frames[659]["state"] != "walk" and frames[780]["state"] == "gather"
    assert (frames[660]["x"], frames[660]["y"]) == HOME
    assert (frames[780]["x"], frames[780]["y"]) == FOUNTAIN
    assert (frames[960]["x"], frames[960]["y"]) == HOME_BEDROOM
    # 所有 beat 连续、无遗漏
    assert day["beats"][0]["start"] == 0
    assert day["beats"][-1]["end"] == 1440
    for a, b in zip(day["beats"], day["beats"][1:]):
        assert a["end"] == b["start"], (a["title"], b["title"])
    # 报告里的数值变化和前后值一致
    for row in day["report"]["lines"] + day["report"]["needs"]:
        assert row["after"] == day["report"]["after"][row["key"]]
        assert row["before"] == day["report"]["before"][row["key"]]
    # 一天里含 3 位小聚镇民、至少一次唱歌和巡唱遇人（报告口径）
    assert any("三位镇民" in b["summary"] for b in day["beats"])
    # 普通日的数值口径固定，防止公式改动把结算悄悄带跑
    assert day["report"]["after"] == {
        "hp": 59.3, "energy": 85, "mood": 65, "reputation": 72, "wealth": 30,
        "belonging": 38, "food": 100, "sleep": 100, "comfort": 54,
    }
    assert sum(1 for f in frames if f["state"] == "walk") == 120
    assert frames[950]["anim"] == "walk" and frames[960]["state"] == "sleep"
    assert all(0 <= m["m"] <= 1440 for m in day["moments"])
    assert [m["m"] for m in day["moments"]] == sorted(m["m"] for m in day["moments"])


def validate_route_in_map() -> None:
    """Ensure the drawn walk-route is the same polyline the frames follow."""
    html = (OUT_DIR / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<polyline id="walkRoute"[^>]*?points="([^"]+)"', html, re.S)
    assert match, "walkRoute polyline missing from town/index.html"
    pixel_points = []
    for pair in match.group(1).split():
        px, py = pair.split(",")
        pixel_points.append((round(float(px) / 12.0, 2), round(float(py) / 7.6, 2)))
    expected = [(round(x, 2), round(y, 2)) for x, y in WALK_ROUTE]
    assert len(pixel_points) == len(expected), (len(pixel_points), len(expected))
    for got, want in zip(pixel_points, expected):
        assert abs(got[0] - want[0]) <= 0.05 and abs(got[1] - want[1]) <= 0.05, (got, want)


def main() -> None:
    day = build()
    validate(day)
    validate_route_in_map()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "day.json").write_text(
        json.dumps(day, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT_DIR / "day.js").write_text(
        "window.POPE_DAY = " + json.dumps(day, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT_DIR / 'day.json'}")
    print(f"wrote {OUT_DIR / 'day.js'}")
    print(f"frames: {len(day['frames'])}; beats: {len(day['beats'])}")


if __name__ == "__main__":
    main()
