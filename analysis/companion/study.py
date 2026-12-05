"""Public counts, clinical feature labels and common selections for both media."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "docs/companion"


def rows(name, folder=None):
    with ((folder or ROOT / "results") / (name + ".csv")).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def supplement(name):
    return rows(name, REPORTS / "tables")


def pct(n, total):
    return f"{n / total:.1%}"


def indexed(data, key, value):
    return {r[key]: int(r[value]) for r in data}


FEATURES = indexed(rows("feature_counts"), "feature", "distinct_accounts")
MATRIX = {r["feature"]: {f: int(n) for f, n in r.items() if f != "feature"} for r in supplement("history_pairs")}
COVER = {(r["domain"], r["measure"]): int(r["count"]) for r in rows("coverage")}
UNITS = indexed(rows("reporting_units"), "measure", "count")
ACCOUNTS = UNITS["processed_distinct_accounts"]
POSTS = COVER["collection", "posts"]
COMMENTS = COVER["collection", "comments"]
QUERIES = supplement("query_yield")
ORIGINS = {r["feature"]: r for r in supplement("feature_source")}
REGIONS = indexed(supplement("history_regions"), "exact_domains", "accounts")
COMPANIONS = indexed(supplement("history_triple_features"), "additional_feature", "accounts")
EVIDENCE = indexed(supplement("triple_evidence"), "evidence_scope", "accounts")
EXACT = {int(r["core_count"]): int(r["account_ever_accounts"]) for r in rows("overlap")}
NESTED = {k: sum(EXACT[j] for j in range(k, 4)) for k in (1, 2, 3)}

LINKED_TRIPLES = EVIDENCE["single_message_episode"] + EVIDENCE["requires_cross_message_linkage"]

LABELS = {
    "A": "Persistent bodily alarm", "B": "Diffuse bodily discomfort", "C": "Intrusive internal sensations",
    "pounding_heartbeat": "Pounding heartbeat", "normal_rate_during_symptoms": "Normal or non-elevated rate",
    "air_hunger": "Air hunger", "breathing_awareness": "Heightened breathing awareness",
    "alarm_without_worry": "Bodily alarm without conscious worry", "head_burning": "Burning in the head",
    "touch_discomfort": "Discomfort with touch", "exaggerated_startle": "Exaggerated startle",
    "pem": "Post-exertional malaise", "head_pressure": "Head pressure", "sound_intolerance": "Sound intolerance",
}
SOURCE_FEATURES = ("pounding_heartbeat", "breathing_awareness", "head_burning", "exaggerated_startle", "touch_discomfort")
MATRIX_FEATURES = ("alarm_without_worry", "touch_discomfort", "breathing_awareness", "pounding_heartbeat", "air_hunger", "exaggerated_startle")
PAIRS = (("pounding_heartbeat", "normal_rate_during_symptoms"), ("air_hunger", "breathing_awareness"),
         ("head_pressure", "head_burning"), ("exaggerated_startle", "sound_intolerance"),
         ("B", "touch_discomfort"), ("A", "alarm_without_worry"))


def label(code):
    return LABELS.get(code, code.replace("_", " ").capitalize())
