"""Safe staged-output entry point for the MOD10A1F daily snow summary builder.

Use this wrapper rather than invoking the historical core builder directly.
The core calculations are preserved unchanged; this wrapper stages the five-file
output set and refuses to overwrite an existing final set.
"""

from __future__ import annotations

from pathlib import Path

try:
    from scripts import build_mod10a1f_daily_governorate_summaries as core
    from scripts.staged_output_set import run_staged_output_set
except ModuleNotFoundError:  # Direct execution: python scripts/<wrapper>.py
    import build_mod10a1f_daily_governorate_summaries as core
    from staged_output_set import run_staged_output_set

ROOT = Path(__file__).resolve().parents[1]
OUT = core.OUT
TRANSACTION = "mod10a1f_daily_summary"
OUTPUT_NAMES = (
    "mod10a1f_daily_governorate_2023_2025.csv",
    "mod10a1f_daily_national_2023_2025.csv",
    "mod10a1f_monthly_governorate_2023_2025.csv",
    "mod10a1f_monthly_national_2023_2025.csv",
    "mod10a1f_daily_summary_metadata_2023_2025.json",
)


def _build_into(stage: Path) -> None:
    original_output = core.OUT
    try:
        core.OUT = stage
        core.build()
    finally:
        core.OUT = original_output


def build() -> str:
    return run_staged_output_set(OUT, TRANSACTION, list(OUTPUT_NAMES), _build_into)


if __name__ == "__main__":
    print(build())
