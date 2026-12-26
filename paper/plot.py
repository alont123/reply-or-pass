"""Rebuild the vector plot with ReportLab and two local Liberation Sans font files."""
import csv
import os
import sys
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor


def make(regular, bold):
    folder = Path(__file__).resolve().parent
    pdfmetrics.registerFont(TTFont("LS", regular))
    pdfmetrics.registerFont(TTFont("LSB", bold))
    with (folder.parent / "results/paired.csv").open(encoding="utf-8", newline="") as src:
        vals = {(r["model"], r["metric"]): r for r in csv.DictReader(src) if r["scope"] == "all"}
    c = canvas.Canvas(str(folder / "effects.pdf"), pagesize=(462, 125), invariant=True,
                      initialFontName="LS", initialFontSize=9, pageCompression=1)
    c.setTitle("Paired change in missed and unsolicited drafts")
    c.setAuthor("")
    ink, mute, grid = "#152737", "#536373", "#D8DFE1"

    def text(x, y, s, align="left", heavy=False, size=9, color=ink):
        c.setFillColor(HexColor(color))
        c.setFont("LSB" if heavy else "LS", size)
        fn = {"left": c.drawString, "right": c.drawRightString, "mid": c.drawCentredString}
        fn[align](x, y, s)

    def line(x, y, xx, yy, color, w):
        c.setLineWidth(w)
        c.setStrokeColor(HexColor(color))
        c.line(x, y, xx, yy)

    models = [("dsc", "DS Flash"), ("dspro", "DS V4 Pro"), ("m31", "MM M3.1"), ("m4", "MM M4")]
    for j, (_, label) in enumerate(models):
        text(2, 87-21*j, label, heavy=True)
        if j < 3:
            line(1, 79-21*j, 460, 79-21*j, grid, .32)
    text(2, 113, "Configuration", heavy=True, size=9.5)
    line(2, 107, 460, 107, ink, .65)
    for col, (metric, title, color) in enumerate((
            ("miss", "Missed replies (pp)", "#006D70"),
            ("intrusion", "Unsolicited drafts (pp)", "#A63B16"))):
        start = 78 + 197*col

        def pos(value):
            return start + 0.98*(float(value)+90)

        text(start+78, 113, title, "mid", True, 10, color)
        for tick in [-80, -40, 0, 40]:
            x = pos(tick)
            line(x, 18, x, 103, mute if not tick else grid, .75 if not tick else .4)
            text(x, 5, str(tick).replace("-", "−"), "mid", size=9, color=mute)
        for j, (m, _) in enumerate(models):
            y = 90-21*j
            r = vals[m, metric]
            lo, mid, hi = (pos(r[k]) for k in ("low_pp", "delta_pp", "high_pp"))
            line(lo, y, hi, y, color, 1.5)
            for x in (lo, hi):
                line(x, y-2.6, x, y+2.6, color, 1)
            c.setFillColor(HexColor(color))
            if col == 0:
                c.circle(mid, y, 3.2, fill=1, stroke=0)
            else:
                c.rect(mid-2.85, y-2.85, 5.7, 5.7, fill=1, stroke=0)
            delta = float(r["delta_pp"])
            label = f"{delta:+.2f}".replace("-", "−") if delta else "0.00"
            text(start+184, y-3, label, "right", True, 9, color)
    c.save()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("python plot.py REGULAR.ttf BOLD.ttf")
    # ReportLab gives SOURCE_DATE_EPOCH precedence over invariant=True.
    # Only clear it in the standalone chart process, never in the parent's shell.
    os.environ.pop("SOURCE_DATE_EPOCH", None)
    make(*sys.argv[1:])
