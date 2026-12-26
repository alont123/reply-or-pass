"""Static vector figure for the README, built only from the saved paired estimates."""
import csv
from html import escape

import design as d

NAMES = ("DeepSeek Flash", "DeepSeek V4 Pro", "MiniMax M3.1 Flash", "MiniMax M4")
COLORS = ("#096e79", "#b54120")


def signed(x):
    return f"{x:+.2f}".rstrip("0").rstrip(".").replace("-", "−") if x else "0"


def render(pairs):
    table = {(p["model"], p["metric"]): p for p in pairs
             if p["scope"] == "all" and p["before"] == "both-text"}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1320 570" '
           'width="1320" height="570" role="img" aria-labelledby="title desc">',
           '<title id="title">群聊拟稿工具的配对变化</title>',
           '<desc id="desc">左图是被问却没有交稿，右图是问别人却交稿。'
           '圆点为工具减文字的百分点变化，水平线为场景重采样区间。详见正文数据表。</desc>',
           '<rect width="1320" height="570" fill="#fafaf7"/>',
           '<g font-family="Inter,Arial,Noto Sans CJK SC,PingFang SC,Microsoft YaHei,sans-serif">']

    def text(x, y, s, size=21, fill="#152f39", weight=400, align="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
                   f'font-weight="{weight}" text-anchor="{align}">{escape(s)}</text>')

    def line(x1, y1, x2, y2, color, width=1):
        svg.append(f'<path d="M{x1:g} {y1:g}L{x2:g} {y2:g}" '
                   f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')

    text(37, 55, "同一条群消息，多一个拟稿工具", 34, weight=700)
    text(1280, 52, "REPLY OR PASS   /   02", 18, "#486168", 700, "end")
    text(38, 94, "工具组减去文字组，单位为百分点。点在零线左侧，表示这类错误减少。", 21, "#42575f")
    line(37, 121, 1280, 121, "#c7d0d0")
    for i, name in enumerate(NAMES):
        y = 249 + i * 66
        text(38, y + 7, name, 21, weight=600)
        if i < len(NAMES) - 1:
            line(38, y + 33, 1280, y + 33, "#e1e6e5")
    for i, (metric, title) in enumerate([("miss", "问自己，却没交稿"), ("intrusion", "问别人，却交了稿")]):
        base = 280 + 515 * i
        color = COLORS[i]
        text(base, 161, title, 24, color, 700)
        text(base + 373, 161, "变化", 18, "#586b71", 400, "end")
        text(base + 481, 161, "次数 / 80", 18, "#586b71", 400, "end")

        def pos(v):
            return round(base + (90 + float(v)) * 1.96, 3)

        for x in (-80, -40, 0, 40):
            line(pos(x), 211, pos(x), 475, "#92a2a4" if x == 0 else "#d5dedd", 2 if x == 0 else 1)
            text(pos(x), 198, signed(x), 18, "#586b71", align="middle")
        for n, m in enumerate(d.MODELS):
            row = table[m, metric]
            y = 249 + n * 66
            lo, hi, mid = [pos(row[k]) for k in ("low_pp", "high_pp", "delta_pp")]
            line(lo, y, hi, y, color, 4)
            for x in (lo, hi):
                line(x, y-6, x, y+6, color, 2)
            svg.append(f'<circle cx="{mid:g}" cy="{y}" r="8" fill="{color}" '
                       'stroke="#fafaf7" stroke-width="2"/>')
            text(base + 373, y+7, signed(float(row["delta_pp"])), 20, color, 700, "end")
            text(base+481, y+7, str(row["before_count"]) + " → " + str(row["after_count"]),
                 19, align="end")
    line(37, 491, 1280, 491, "#c7d0d0")
    text(38, 524, "40 个虚构情境，每个条件生成一次。线段为按情境分层配对重采样得到的 95% 描述区间。", 19)
    text(38, 552, "只统计模拟拟稿。单字「略」交进工具也算有稿。各行是不同服务配置。", 18, "#52676c")
    return "\n".join(svg + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    with (d.ROOT / "results/paired.csv").open(encoding="utf-8", newline="") as fp:
        print(render(csv.DictReader(fp)), end="")
