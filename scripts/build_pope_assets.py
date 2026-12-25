#!/usr/bin/env python3
"""把 animations/pope.html 的角色同步进小镇页面。

小镇页面只需要角色的 SVG 和动作 CSS；为了不复制一份容易走样的动画，
这个脚本直接读取现有的动画预览页，抽出 #pope 的 SVG 和动作样式：

1. 写 town/pope.css；
2. 把 SVG 内联进 town/index.html 的 POPE_SVG_START / END 标记之间。

内联而不是放在 iframe 里，是为了让 Safari、本地 file:// 页面和
各种内置预览窗口都能直接看到角色，不受跨文档加载限制。

改动 animations/pope.html 后重新运行：
    python3 scripts/build_pope_assets.py
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "animations" / "pope.html"
CSS_TARGET = ROOT / "town" / "pope.css"
INDEX_TARGET = ROOT / "town" / "index.html"
SVG_START = "<!-- POPE_SVG_START -->"
SVG_END = "<!-- POPE_SVG_END -->"


EXTRA_CSS = """
/* ---- 小镇内联角色：只改尺寸和 idle，其他动画来自 animations/pope.html ---- */
#pope {
  display: block;
  width: 100%;
  height: 100%;
  max-width: none;
  filter: drop-shadow(0 14px 12px rgba(41, 30, 20, .15));
  pointer-events: none;
}
#pope[data-action="idle"] #popeFigure {
  animation: town-idle-breathe 4.8s ease-in-out infinite;
}
#pope[data-action="idle"] #popeHead {
  animation: town-idle-head 6.4s ease-in-out infinite;
}
#pope[data-action="idle"][data-prop="book"] #popeHandsBook {
  display: block;
}
#pope[data-action="idle"][data-prop="book"] #popeBook {
  animation: town-idle-book 4.2s ease-in-out infinite;
}
@keyframes town-idle-breathe {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-1.6px); }
}
@keyframes town-idle-head {
  0%, 100% { transform: translateY(0) rotate(-.4deg); }
  50% { transform: translateY(1.2px) rotate(.5deg); }
}
@keyframes town-idle-book {
  0%, 100% { transform: translateY(0) rotate(-1deg); }
  50% { transform: translateY(-1.5px) rotate(1deg); }
}
@media (prefers-reduced-motion: reduce) {
  #pope *, #pope *::before, #pope *::after { animation: none !important; }
}
"""


def extract_parts(html: str) -> tuple[str, str]:
    svg_start = html.index('<svg id="pope"')
    svg_end = html.index("</svg>", svg_start) + len("</svg>")
    svg = html[svg_start:svg_end]

    style_start = html.index("<style>") + len("<style>")
    style_end = html.index("</style>", style_start)
    css = html[style_start:style_end]
    css_start = css.index("/* ---- Figma character ---- */")
    css_end = css.index("@media", css_start)
    css = css[css_start:css_end]

    # 初始不要走路；动作由小镇 app.js 通过 data-action / data-prop 决定。
    svg = re.sub(
        r'(<svg id="pope"[^>]*?)data-action="[^"]*"',
        r'\1data-action="idle"',
        svg, count=1,
    )
    svg = re.sub(
        r'(<svg id="pope"[^>]*?)data-prop="[^"]*"',
        r'\1data-prop="none"',
        svg, count=1,
    )
    return css, svg


def sync_index(svg: str) -> None:
    """把角色 SVG 写进 index.html 的两个标记之间，重复运行不会重复叠加。"""
    html = INDEX_TARGET.read_text(encoding="utf-8")
    start = html.index(SVG_START) + len(SVG_START)
    end = html.index(SVG_END, start)
    indented_svg = textwrap.indent(svg, "            ")
    new_html = html[:start] + "\n" + indented_svg + "\n            " + html[end:]
    INDEX_TARGET.write_text(new_html, encoding="utf-8")


def main() -> None:
    html = SOURCE.read_text(encoding="utf-8")
    css, svg = extract_parts(html)
    CSS_TARGET.write_text(
        ":root{--accent:#c2664c;--gold:#c99a4e}\n" + css + EXTRA_CSS,
        encoding="utf-8",
    )
    sync_index(svg)
    print(f"wrote {CSS_TARGET} ({len(css):,} chars of character CSS)")
    print(f"inlined #pope SVG into {INDEX_TARGET} ({len(svg):,} chars)")


if __name__ == "__main__":
    main()
