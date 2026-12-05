"""Reproduce the additional descriptive analyses from the corrected research database."""
import argparse
import csv
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))
from aggregate import SUPPORT, csv_file, presentations


def read(name):
    with (ROOT / "results" / (name + ".csv")).open(newline="") as stream:
        return list(csv.DictReader(stream))


def derive(db, output):
    output.mkdir(parents=True, exist_ok=True)
    terms = list(db.execute("""
        WITH matches AS (SELECT thread, COUNT(*) AS terms FROM membership GROUP BY thread)
        SELECT query, COUNT(*), SUM(terms=1) FROM membership JOIN matches USING(thread)
        GROUP BY query ORDER BY COUNT(*) DESC, query
    """))
    expected = {r["measure"]: int(r["count"]) for r in read("coverage") if r["domain"] == "query_membership"}
    assert {q: n for q, n, single in terms} == expected
    csv_file(output, "query_yield", ("phrase", "posts", "exclusive_posts"), terms)

    origins = list(db.execute("""
        WITH source AS (
          SELECT o.feature, m.account, MAX(m.pos=0) AS opener, MAX(m.pos>0) AS reply
          FROM observation o JOIN message m USING(n)
          WHERE m.account IS NOT NULL AND o.assertion IN ('clear','interpreted')
          GROUP BY o.feature, m.account)
        SELECT feature, SUM(opener AND NOT reply), SUM(opener AND reply),
               SUM(reply AND NOT opener), COUNT(*)
        FROM source GROUP BY feature ORDER BY feature
    """))
    marginal = {r["feature"]: int(r["distinct_accounts"]) for r in read("feature_counts")}
    assert {code: total for code, a, b, c, total in origins} == marginal
    assert all(a+b+c == total for _, a, b, c, total in origins)
    csv_file(output, "feature_source", ("feature", "opener_only", "both_sources", "reply_only", "accounts"), origins)

    obs = list(db.execute("SELECT o.id,o.n,o.feature,o.episode,o.assertion,m.account FROM observation o JOIN message m USING(n)"))
    links = list(db.execute("SELECT * FROM episode_link"))
    coherent, ever, unresolved = presentations(obs, links, SUPPORT)
    core = set("ABC")
    regions = Counter("".join(sorted(core & features)) for features in ever.values() if core & features)
    combos = {r["core_features"]: r for r in read("core_combinations")}
    for mask, row in combos.items():
        assert sum(n for region, n in regions.items() if set(mask) <= set(region)) == int(row["account_ever"])
    csv_file(output, "history_regions", ("exact_domains", "accounts"), sorted(regions.items()))

    # Use the same feature vocabulary as the frozen same-presentation matrix.
    # A set intersection counts an account once, regardless of message or episode.
    original_matrix = read("coreporting_matrix")
    codes = [k for k in original_matrix[0] if k != "feature"]
    accounts_by_feature = {code: {a for a, features in ever.items() if code in features} for code in codes}
    matrix_rows = []
    for row in original_matrix:
        a = row["feature"]
        counts = [len(accounts_by_feature[a] & accounts_by_feature[b]) for b in codes]
        assert all(n >= int(row[b]) for b, n in zip(codes, counts))
        assert counts[codes.index(a)] == marginal[a]
        matrix_rows.append([a, *counts])
    csv_file(output, "history_pairs", ("feature", *codes), matrix_rows)

    triple_accounts = set.intersection(*(accounts_by_feature[k] for k in "ABC"))
    assert len(triple_accounts) == regions["ABC"]
    added = [r["additional_feature"] for r in read("three_core_extensions")]
    fatigue = triple_accounts & accounts_by_feature["fatigue"]
    pem = triple_accounts & accounts_by_feature["pem"]
    csv_file(output, "history_triple_features", ("additional_feature", "accounts"),
             [(f, len(triple_accounts & accounts_by_feature[f])) for f in added]
             + [("fatigue_and_pem", len(fatigue & pem)), ("fatigue_or_pem", len(fatigue | pem))])

    triples = {a: [g for g in groups if core <= g] for a, groups in coherent.items() if any(core <= g for g in groups)}
    assert len(triples) == int(combos["ABC"]["coherent_contains"])
    single = {r[0] for r in db.execute("""
        SELECT DISTINCT account FROM (
          SELECT account,o.n,episode FROM observation o JOIN message m USING(n)
          WHERE account IS NOT NULL AND episode IS NOT NULL AND feature IN ('A','B','C')
          AND assertion IN ('clear','interpreted')
          GROUP BY account,o.n,episode HAVING COUNT(DISTINCT feature)=3)
    """)}
    assert single <= triples.keys()
    csv_file(output, "triple_evidence", ("evidence_scope", "accounts"), [
        ("single_message_episode", len(single)), ("requires_cross_message_linkage", len(triples)-len(single)),
        ("history_without_coherent_triple", regions["ABC"]-len(triples))])
    extra = {r["additional_feature"]: int(r["coherent_accounts"]) for r in read("three_core_extensions")}
    for feature, count in extra.items():
        assert sum(any(feature in g for g in groups) for groups in triples.values()) == count
    both = sum(any({"fatigue", "pem"} <= g for g in groups) for groups in triples.values())
    either = sum(any({"fatigue", "pem"} & g for g in groups) for groups in triples.values())
    csv_file(output, "triple_companions", ("feature_in_qualifying_presentation", "accounts"),
             [*sorted(extra.items()), ("fatigue_and_pem_together", both), ("fatigue_or_pem", either)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "work/companion-tables")
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        derive(db, args.out)
