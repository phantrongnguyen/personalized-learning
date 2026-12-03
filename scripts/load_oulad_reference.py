"""Load the exact members of selected published comparison cohorts into a local demo clone."""

import argparse
import asyncio
import json
from pathlib import Path

import pandas as pd
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from build_student_indicator_reference import KEYS, digest_file, with_assessment_evidence
from load_oulad_case import BACKEND, load, verify
from load_oulad_cohort import source_checksums
from prepare_oulad_case import build_case


def prepare(snapshot, processed, cohorts):
    reference = json.loads((BACKEND / "artifacts/student_indicator_reference_75.json").read_text(encoding="utf-8"))
    hashes = source_checksums(processed)
    if digest_file(snapshot) != reference["snapshot_sha256"] or hashes != reference["source_sha256"]:
        raise ValueError("Inputs do not match the published comparison artifact")
    frame = pd.read_parquet(snapshot)
    frame = frame.loc[frame.split.eq(reference["split"]) & frame.final_result.eq(reference["final_result"])]
    cases = []
    for name in cohorts:
        module, term = name.split("/")
        expected = reference["cohorts"][name]
        group = with_assessment_evidence(
            frame.loc[frame.code_module.eq(module) & frame.code_presentation.eq(term)], processed
        )
        medians = {key: round(float(value), 6) for key, value in group[list(KEYS)].median().items()}
        if (len(group) != expected["sample_size"] or not group.cutoff_day.eq(expected["cutoff_day"]).all()
                or medians != expected["medians"]):
            raise ValueError(f"{name}: membership or medians do not match the published comparison")
        for student_id in sorted(group.id_student):
            case = build_case(processed, module, term, int(student_id), hashes)
            try:
                features = verify(case, processed, hashes)
            except ValidationError as exc:
                errors = [(error["loc"], error["type"]) for error in exc.errors()]
                if errors != [(("active_day_ratio",), "less_than_equal")]:
                    raise
                # Keep the enrollment visible without silently clipping the research value.
                features = None
            cases.append((case, features))
        print(f"{name}: verified {len(group)} reference enrollments", flush=True)
    return cases


async def import_all(cases, url, lecturer):
    for case, features in cases:
        await load(case, features, url, lecturer, reuse_profile=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--parquet-dir", required=True, type=Path)
    parser.add_argument("--cohort", required=True, action="append")
    parser.add_argument("--lecturer-code", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    from core.config import settings

    url = make_url(settings.async_database_url)
    if url.host not in ("localhost", "127.0.0.1", "::1") or not (url.database or "").endswith("_oulad"):
        parser.error("Set DATABASE_URL to a local, isolated *_oulad database")
    cases = prepare(args.snapshot, args.parquet_dir, dict.fromkeys(args.cohort))
    print(f"{sum(features is None for _, features in cases)} enrollments outside the prediction contract", flush=True)
    if args.apply:
        asyncio.run(import_all(cases, url, args.lecturer_code))
    else:
        print(f"Dry run: {len(cases)} enrollments; no database writes.")


if __name__ == "__main__":
    main()
