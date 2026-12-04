"""Refresh the reviewed publication view from the frozen final artifacts."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from accept import FEATURES
from report import render

BASE = Path(__file__).resolve().parent
FINAL = BASE / "results"
PUBLIC = BASE.parent / "results"
FIXED = ("reporting_units.csv", "coreporting_matrix.csv")
TREATMENTS = {"magnesium", "low-dose naltrexone", "vitamin d", "famotidine",
              "cetirizine", "rest", "n-acetylcysteine"}
ASSOCIATIONS = {
    ("cognitive_complaint", "fatigue", ""),
    ("cognitive_anxiety", "secondary_distress", ""),
    ("cognitive_anxiety", "cognitive_complaint", "fatigue"),
    ("cognitive_complaint", "fatigue", "sleep_disturbance"),
}
EXTENSIONS = {"sleep_disturbance", "fatigue", "cognitive_anxiety", "cognitive_complaint", "pem"}


def select_rows(directory, name, keep):
    with (FINAL / name).open(newline="", encoding="utf-8") as source:
        rows = csv.DictReader(source)
        with (directory / name).open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=rows.fieldnames)
            writer.writeheader()
            writer.writerows(row for row in rows if keep(row))


def prepare(directory):
    for name in FIXED:
        shutil.copyfile(FINAL / name, directory / name)
    for name in ("overlap.csv", "core_combinations.csv"):
        select_rows(directory, name, lambda r: r["support"] == "inclusive")
    select_rows(directory, "coverage.csv", lambda r: r["measure"] != "unresolved_clear")
    select_rows(directory, "feature_counts.csv", lambda r:
                r["feature"] in FEATURES and r["highest_inclusive_overlap"] == "all"
                and r["support"] == "inclusive" and r["provenance"] == "any")
    select_rows(directory, "associated_combinations.csv", lambda r:
                (r["feature_1"], r["feature_2"], r["feature_3"]) in ASSOCIATIONS)
    select_rows(directory, "three_core_extensions.csv", lambda r: r["additional_feature"] in EXTENSIONS)
    select_rows(directory, "treatment_response.csv", lambda r:
                r["highest_inclusive_overlap"] == "all" and r["name_scope"] == "named"
                and r["treatment"] in TREATMENTS)
    start = json.loads((BASE / "state/run.json").read_text())["start_utc"]
    metadata = {"start_utc": start, "collection_commit": "8b6ddfe3f2c98b40e52c1732d9916a3b5b06123c",
                "canonical_threads_git_tree": "fa851162fc470332751a65154343e833ca7d8693"}
    (directory / "snapshot.json").write_text(json.dumps(metadata, indent=2) + "\n")
    render(directory, directory / "results.pdf", directory / "snapshot.json")


def main():
    # Verify the entire candidate set before replacing any reviewed output.
    expected = (PUBLIC / "SHA256SUMS").read_text().splitlines()
    with TemporaryDirectory(dir=PUBLIC) as temp:
        directory = Path(temp)
        prepare(directory)
        files = sorted(directory.iterdir())
        actual = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in files]
        if expected != actual:
            raise SystemExit("Results differ from the reviewed snapshot. Inspect the final inputs.")
        for path in files:
            path.replace(PUBLIC / path.name)


if __name__ == "__main__":
    main()
