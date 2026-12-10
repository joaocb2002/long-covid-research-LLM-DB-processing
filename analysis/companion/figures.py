"""Draw the two Results figures and the website source-comparison chart as vector PDFs and 360 dpi PNGs."""
import argparse
import subprocess
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from study import ACCOUNTS, NESTED, FEATURES, MATRIX, MATRIX_FEATURES, ORIGINS, REGIONS, REPORTS, SOURCE_FEATURES, label, pct

WIDTH = 468  # 6.5 inches at print size
OUT = REPORTS / "figures"


def canvas(name, height):
    return Canvas(str(OUT / (name + ".pdf")), pagesize=(WIDTH, height), invariant=1)


def text(c, x, y, string, size=11, align="left", bold=False, gray=.06):
    c.setFillGray(gray)
    c.setFont("TNR-Bold" if bold else "TNR", size)
    draw = {"left": c.drawString, "center": c.drawCentredString, "right": c.drawRightString}[align]
    draw(x, y, str(string))


def line(c, x1, y1, x2, y2, gray=.58):
    c.setLineWidth(.55)
    c.setStrokeGray(gray)
    c.line(x1, y1, x2, y2)


def sources():
    c = canvas("report-source", 164)
    shades = (.22, .62, .93)
    for x, name, shade in zip((6, 148, 287), ("Replies only", "Both message types", "Opening posts only"), shades):
        c.setFillGray(shade)
        c.setStrokeGray(.38)
        c.rect(x, 149, 10, 7, fill=1)
        text(c, x+15, 148, name, 10)
    text(c, 3, 125, "Reported feature", bold=True)
    text(c, 377, 125, "Replies only", 10, "right", True)
    text(c, 465, 125, "All accounts", 10, "right", True)
    line(c, 3, 120, 465, 120)
    for index, code in enumerate(SOURCE_FEATURES):
        row = ORIGINS[code]
        n = FEATURES[code]
        y = 101 - 22*index
        text(c, 3, y, label(code))
        x = 151
        for key, shade in zip(("reply_only", "both_sources", "opener_only"), shades):
            width = 151 * int(row[key]) / n
            c.setFillGray(shade)
            c.rect(x, y-.5, width, 9.5, stroke=0, fill=1)
            x += width
        text(c, 377, y, pct(int(row["reply_only"]), n), 11, "right")
        text(c, 465, y, f"{n:,}", 11, "right")
    c.save()


def heatmap():
    c = canvas("domain-correlates", 207)
    text(c, 3, 170, "Reported feature", bold=True)
    text(c, 337, 194, "Symptom domain", 11, "center", True)
    columns = (
        (237, "A", ("Alarm",)),
        (326, "B", ("Body pain or", "discomfort")),
        (419, "C", ("Increased interoceptive", "awareness")),
    )
    for x, code, lines in columns:
        for i, words in enumerate(reversed(lines)):
            text(c, x, 170 + i * 10, words, 9.5, "center", True)
        text(c, x, 155, f"n = {FEATURES[code]:,}", 10, "center")
    line(c, 3, 149, 465, 149)
    for i, feature in enumerate(MATRIX_FEATURES):
        y = 131 - 24 * i
        text(c, 3, y, label(feature), 10.1)
        for x, code, _ in columns:
            n, denom = MATRIX[feature][code], FEATURES[code]
            shade = 0.97 - 0.60 * min(n / denom * 2, 1)
            c.setFillGray(shade)
            c.rect(x - 43, y - 5.8, 86, 20.8, stroke=0, fill=1)
            text(
                c,
                x,
                y,
                f"{n:,} ({pct(n, denom)})",
                10.7,
                "center",
                gray=1 if shade < 0.48 else 0,
            )
    c.save()


def venn():
    c = canvas("domain-intersections", 295)
    text(
        c,
        234,
        281,
        "Symptom domains in selected r/covidlonghaulers posts and replies",
        12,
        "center",
        True,
    )
    for x, name, n in (
        (78, "All identifiable accounts", ACCOUNTS),
        (235, "At least one domain", NESTED[1]),
        (390, "No domain documented", ACCOUNTS - NESTED[1]),
    ):
        text(c, x, 260, name, 10.5, "center")
        value = f"{n:,}" if n == ACCOUNTS else f"{n:,} ({pct(n, ACCOUNTS)})"
        text(c, x, 245, value, 12, "center", True)
    line(c, 20, 236, 448, 236)
    c.setLineWidth(0.9)
    c.setStrokeGray(0.22)
    for x, y in ((196, 140), (272, 140), (234, 80)):
        c.circle(x, y, 60)
    for code, (x, y) in {
        "A": (169, 146),
        "B": (299, 146),
        "C": (234, 52),
        "AB": (234, 163),
        "AC": (199, 103),
        "BC": (269, 103),
        "ABC": (234, 121),
    }.items():
        text(c, x, y, f"{REGIONS[code]:,}", 12, "center", True)
    for x, y, code, side in (
        (134, 219, "A", "center"),
        (335, 219, "B", "center"),
        (234, 7, "C", "center"),
    ):
        string = f"{label(code)} ({FEATURES[code]:,})"
        text(c, x, y, string, 11.5, side, True)
    line(c, 143, 212, 156, 185)
    line(c, 324, 212, 314, 183)
    c.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "font_directory", type=Path, help="Contains Times.TTF and Timesbd.TTF"
    )
    args = parser.parse_args()
    for face, filename in (("TNR", "Times.TTF"), ("TNR-Bold", "Timesbd.TTF")):
        pdfmetrics.registerFont(TTFont(face, str(args.font_directory / filename)))
    OUT.mkdir(exist_ok=True, parents=True)
    sources()
    heatmap()
    venn()
    for name in ("report-source", "domain-correlates", "domain-intersections"):
        subprocess.run(["pdftoppm", "-png", "-r", "360", "-singlefile", str(OUT / (name+".pdf")), str(OUT/name)], check=True)
