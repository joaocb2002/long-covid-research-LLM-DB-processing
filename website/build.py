"""Build the research page from the versioned documents and verified aggregates."""
import hashlib
import json
import shutil
import sys
from html import escape
from pathlib import Path
from string import Template

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
sys.path.insert(0, str(ROOT / "analysis/companion"))
from study import (ACCOUNTS, COMPANIONS, COVER, EVIDENCE, FEATURES, MATRIX, MATRIX_FEATURES, NESTED, LINKED_TRIPLES,
                   ORIGINS, PAIRS, POSTS, QUERIES, REGIONS, REPORTS, SOURCE_FEATURES, label, pct)

SITE = ROOT / "work/pages/long-covid-research-LLM-DB-processing"
BASE = ROOT / "results"


def verify(folder):
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch: {folder.name}/{name}")


def row(items):
    head, *values = items
    return '<tr><th scope="row">' + escape(str(head)) + '</th>' + ''.join(
        '<td>' + escape(str(v)) + '</td>' for v in values) + '</tr>'


def build():
    verify(BASE)
    verify(REPORTS)
    queries = []
    for r in QUERIES:
        n, exclusive = int(r["posts"]), int(r["exclusive_posts"])
        queries.append(f'<tr><th scope="row">{escape(r["phrase"])}</th><td><span class="query-track" aria-hidden="true">'
                       f'<i style="width:{100*n/int(QUERIES[0]["posts"]):.5f}%"></i></span>{n:,}</td>'
                       f'<td>{pct(n, POSTS)}</td><td>{exclusive:,}</td></tr>')
    pairs = [row((label(a), label(b), f"{MATRIX[a][b]:,}", f"{MATRIX[a][b]:,} / {FEATURES[a]:,} ({pct(MATRIX[a][b],FEATURES[a])})")) for a,b in PAIRS]
    origins = []
    for code in SOURCE_FEATURES:
        record = ORIGINS[code]
        origins.append(row([label(code)] + [f"{int(record[k]):,}" for k in ("opener_only", "both_sources", "reply_only", "accounts")]))
    matrix_rows = [row([label(code), f"{FEATURES[code]:,}"] + [f"{MATRIX[code][k]:,} ({pct(MATRIX[code][k], FEATURES[code])})" for k in "ABC"]) for code in MATRIX_FEATURES]
    opts = "".join(f'<option value="{f}">{escape(label(f))}</option>' for f in sorted(MATRIX, key=label))
    features = "".join(f'<tr data-code="{escape(f)}"><th scope="row">{escape(label(f))}</th>'
                       f'<td>{n:,}</td><td>{pct(n,ACCOUNTS)}</td></tr>' for f,n in sorted(FEATURES.items(),key=lambda item:-item[1]))
    counts = dict(terms="".join(queries), pairs="".join(pairs), origins="".join(origins), heat="".join(matrix_rows),
                  regions="".join(row((k, f"{REGIONS[k]:,}")) for k in ("A","B","C","AB","AC","BC","ABC")),
                  features=features, options=opts, matrix=json.dumps(MATRIX, separators=(",",":")),
                  one=f"{NESTED[1]:,}", two=f"{NESTED[2]:,}", three=NESTED[3],
                  share_two=pct(NESTED[2], ACCOUNTS), share_three=pct(NESTED[3], ACCOUNTS),
                  linked=LINKED_TRIPLES, single=EVIDENCE["single_message_episode"],
                  either=COMPANIONS["fatigue_or_pem"], either_pct=pct(COMPANIONS["fatigue_or_pem"],NESTED[3]),
                  accounts=f"{ACCOUNTS:,}", breathing=MATRIX["air_hunger"]["breathing_awareness"],
                  pounding=MATRIX["pounding_heartbeat"]["normal_rate_during_symptoms"],
                  batches=f'{COVER["batch","accepted"]:,}')
    html = Template((SOURCE / "index.html.in").read_text()).substitute(counts)
    files = {f: SOURCE / f for f in ("site.css", "explore.js")}
    files.update({f"fonts/{f}": SOURCE/"fonts"/f for f in ("DMSans.ttf", "DMSans-OFL.txt")})
    files.update({f"downloads/{f}": BASE / f for f in ("results.pdf","coreporting_matrix.csv","coverage.csv",
                  "feature_counts.csv","overlap.csv","core_combinations.csv","three_core_extensions.csv")})
    files["downloads/long-covid-reddit-analysis-plan.pdf"] = ROOT/"docs/long-covid-reddit-analysis-plan.pdf"
    for filename in ("Methods.pdf", "Results.pdf"):
        # Keep the original aggregate report and the new Results manuscript distinct on case-insensitive hosts.
        files["manuscripts/"+filename] = REPORTS/filename
    for cat, names in (("tables", ("query_yield", "triple_evidence", "triple_companions", "history_regions","feature_source","history_pairs","history_triple_features")),
                       ("figures", ("report-source", "domain-correlates", "domain-intersections"))):
        for name in names:
            for ext in (("csv",) if cat=="tables" else ("pdf","png")):
                path = f"{cat}/{name}.{ext}"
                files[path] = REPORTS/path
    existing = {p.relative_to(SITE).as_posix() for p in SITE.rglob("*") if not p.is_dir()}
    if unexpected := existing - files.keys() - {"index.html"}:
        raise ValueError(f"Unexpected files in the build directory: {sorted(unexpected)}")
    for filename, src in files.items():
        dest = SITE / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    (SITE / "index.html").write_text(html, encoding="utf-8")
    print(SITE)


if __name__ == "__main__":
    build()
