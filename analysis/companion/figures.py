"""Draw the three manuscript figures as vector PDFs and 360 dpi PNGs."""
import argparse
import subprocess
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from study import FEATURES, MATRIX, MATRIX_FEATURES, ORIGINS, REGIONS, REPORTS, SOURCE_FEATURES, label, pct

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
    c = canvas("domain-correlates", 198)
    text(c, 3, 184, "Both reported anywhere in the same account’s selected history", 11.5, bold=True)
    xs = (270, 345, 420)
    text(c, 3, 163, "Reported feature", bold=True)
    text(c, 222, 163, "Accounts", 10, "right", True)
    for x, label_text in zip(xs, ("A · Alarm", "B · Discomfort", "C · Awareness")):
        text(c, x, 163, label_text, 10, "center", True)
    line(c, 3, 156, 462, 156)
    for i, code in enumerate(MATRIX_FEATURES):
        y = 138-i*23
        text(c, 3, y, label(code), 10.8)
        text(c, 222, y, f"{FEATURES[code]:,}", 11, "right")
        for x, domain in zip(xs, "ABC"):
            n = MATRIX[code][domain]
            share = n/FEATURES[code]
            shade = .97-.79*share
            c.setFillGray(shade)
            c.rect(x-36, y-5.5, 72, 21, stroke=0, fill=1)
            text(c, x, y, pct(n, FEATURES[code]), 11.2, "center", gray=1 if shade < .45 else 0)
    c.save()


def venn():
    c = canvas("domain-intersections", 220)
    text(c, 3, 205, "Distinct accounts across their selected posting history", 11.5, bold=True)
    c.setStrokeGray(.22)
    c.setLineWidth(.95)
    for x, y in ((103, 133), (179, 133), (141, 72)):
        c.circle(x, y, 61)
    coords = {"A": (78, 140), "B": (201, 140), "C": (141, 46), "AB": (141, 153),
              "AC": (105, 97), "BC": (177, 97), "ABC": (141, 111)}
    for mask, (x, y) in coords.items():
        text(c, x, y, f"{REGIONS[mask]:,}", 11.6, "center", True)
    text(c, 39, 177, "A", 16, bold=True)
    text(c, 231, 177, "B", 16, bold=True)
    text(c, 202, 25, "C", 16, bold=True)
    for i, (domain, name) in enumerate(zip("ABC", ("Persistent bodily alarm", "Diffuse bodily discomfort", "Intrusive internal sensations"))):
        y = 157-i*57
        text(c, 264, y, domain+"   "+name, 12, bold=True)
        text(c, 284, y-18, f"{FEATURES[domain]:,} accounts", 11)
    c.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font_directory", type=Path, help="Contains Times.TTF and Timesbd.TTF")
    args = parser.parse_args()
    for face, filename in (("TNR", "Times.TTF"), ("TNR-Bold", "Timesbd.TTF")):
        pdfmetrics.registerFont(TTFont(face, str(args.font_directory / filename)))
    OUT.mkdir(exist_ok=True, parents=True)
    sources()
    heatmap()
    venn()
    for name in ("report-source", "domain-correlates", "domain-intersections"):
        subprocess.run(["pdftoppm", "-png", "-r", "360", "-singlefile", str(OUT / (name+".pdf")), str(OUT/name)], check=True)
