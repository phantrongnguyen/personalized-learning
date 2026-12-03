"""Build aggregate-only references from a verified cutoff-75 research snapshot."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd
from prepare_oulad_case import FILES

KEYS = ("clicks_recent_7", "clicks_recent_30", "days_since_last_activity", "submission_rate",
        "late_submissions_to_t", "total_clicks_to_t", "clicks_resource_to_t", "clicks_url_to_t",
        "active_days_to_t", "active_day_ratio", "assessments_submitted_to_t")
ENROLLMENT = ["code_module", "code_presentation", "id_student"]


def digest_file(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def with_assessment_evidence(reference, processed):
    assessments = pd.read_parquet(processed / "assessments.parquet",
                                  columns=[*ENROLLMENT[:2], "id_assessment", "date"])
    submissions = pd.read_parquet(processed / "studentAssessment.parquet",
                                  columns=["id_student", "id_assessment", "date_submitted"])
    due = reference[ENROLLMENT + ["cutoff_day"]].merge(assessments, on=ENROLLMENT[:2])
    due = due.loc[due.date.between(0, due.cutoff_day)].merge(
        submissions, on=["id_student", "id_assessment"], how="left", validate="many_to_one",
    )
    due = due.assign(submitted=due.date_submitted.le(due.cutoff_day),
                     invalid=due.date_submitted.lt(0))
    due["late"] = due["submitted"] & due.date_submitted.gt(due.date)
    progress = due.groupby(ENROLLMENT).agg(
        submission_rate=("submitted", "mean"),
        assessments_submitted_to_t=("submitted", "sum"),
        late_submissions_to_t=("late", "sum"),
        invalid=("invalid", "any"),
    )
    progress = progress.loc[~progress.invalid].drop(columns="invalid")
    return reference.drop(columns=["submission_rate", "assessments_submitted_to_t", "late_submissions_to_t"]).merge(
        progress, on=ENROLLMENT, validate="one_to_one",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("processed", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    manifest = json.loads(args.snapshot.with_name("data_manifest.json").read_text(encoding="utf-8"))
    digest = digest_file(args.snapshot)
    if not manifest["source_hashes_match_thesis"] or manifest["datasets"]["0.75"]["sha256"] != digest:
        raise ValueError("Snapshot does not match the verified research manifest")
    frame = pd.read_parquet(args.snapshot)
    if (not frame.cutoff.eq(.75).all() or not frame.cutoff_mode.eq("fraction").all()
            or frame.duplicated(["id_student", "code_module", "code_presentation"]).any()
            or frame.groupby("id_student").split.nunique().gt(1).any()):
        raise ValueError("Invalid cutoff or group split")
    reference = frame.loc[frame.split.eq("train") & frame.final_result.eq("Distinction"), :]
    reference = with_assessment_evidence(reference, args.processed)
    cohorts = {}
    for (module, term), group in reference.groupby(["code_module", "code_presentation"]):
        values = group[list(KEYS)]
        if group.cutoff_day.nunique() != 1 or values.isna().any().any() or (values < 0).any().any():
            raise ValueError(f"Invalid reference data in {module}/{term}")
        cohorts[f"{module}/{term}"] = {
            "cutoff_day": int(group.cutoff_day.iloc[0]),
            "sample_size": len(group),
            "medians": {key: round(float(value), 6) for key, value in values.median().items()},
        }
    artifact = {"cutoff_fraction": .75, "source": "OULAD research snapshot", "snapshot_sha256": digest,
                "split": "train", "split_seed": manifest["split_seed"], "final_result": "Distinction",
                "source_sha256": {name: digest_file(args.processed / f"{name}.parquet") for name in FILES},
                "statistic": "median", "cohorts": cohorts}
    args.output.write_text(json.dumps(artifact, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
