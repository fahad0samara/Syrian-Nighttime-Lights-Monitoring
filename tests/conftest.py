"""Public-clone test policy for evidence-backed research tests.

The public Git repository intentionally excludes the local data/ and outputs/
trees. In a source-only clone, tests that depend on those registered evidence
files are skipped with an explicit reason; they continue to execute normally
on the private project workspace where the evidence is present.
"""

from __future__ import annotations

import ast
from pathlib import Path
from types import ModuleType

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# These modules assert against private evidence snapshots or generated
# analytical outputs that are deliberately not distributed in the public clone.
PRIVATE_EVIDENCE_TEST_MODULES = {
    "test_authoritative_manifest_pointer_consistency.py",
    "test_calibration_reprocessing_lineage.py",
    "test_event_window_spatial_sensitivity.py",
    "test_event_window_spatial_sensitivity_v2.py",
    "test_high_tail_pixel_monthly_trajectories.py",
    "test_high_tail_pixel_spatial_components.py",
    "test_high_tail_pixel_temporal_persistence.py",
    "test_jan2024_qa1_spatial_concentration.py",
    "test_jan2024_qa_num_lwm_governorate.py",
    "test_jan2024_qa_snow_landwater_intersections.py",
    "test_local_environment_reproducibility_inventory.py",
    "test_mask_rounding_semantics.py",
    "test_merra2_hourly_syria_subset_pilot_20261206.py",
    "test_national_governorate_aggregation_comparability.py",
    "test_national_governorate_reconciliation.py",
    "test_noaa20_syria_polygon_subsets.py",
    "test_phase4do_area_method_comparison.py",
    "test_qa_num_metadata_distribution_29_months.py",
    "test_release_candidate_delivery_lineage.py",
    "test_release_candidate_temporal_coverage.py",
    "test_temporal_indicator_semantics.py",
    "test_temporal_quality_confounding.py",
    "test_vnp46a3_inputpointer_coverage.py",
    "test_vnp46a3_missing_input_evidence_crosswalk.py",
    "test_vnp46a3_processing_metadata.py",
    "test_quality_strata_temporal_stability.py",
    "test_radiance_tail_influence.py",
    "test_raw_qa_num_radiance_harmonized_reconciliation.py",
    "test_event_window_input_coverage_context.py",
    "test_fixed_grid_paired_pixel_sensitivity.py",
    "test_fixed_grid_spatial_cluster_tail_review.py",
    "test_independent_validation_gap_assessment.py",
    "test_lwm_radiance_qa_crosstab.py",
    "test_mcd19a2_dust_candidate_qa_breakdown.py",
    "test_mcd19a2_dust_pixel_forensics.py",
    "test_mod10a1_daily_snow_screen.py",
    "test_mod10a1_metadata_lineage_correction.py",
    "test_mod10cm_29_month_raw_reconciliation_qa_audit.py",
    "test_mod10cm_full_local_metadata_reaudit.py",
    "test_platform_lut_provenance_local_reaudit.py",
    "test_scientific_release_gate_reconciliation.py",
    "test_snow_closure_invariants.py",
}
# A few tests may create empty data/readiness folders. Detect the private
# October evidence roots, not merely the existence of the top-level folders.
PRIVATE_EVIDENCE_AVAILABLE = (PROJECT_ROOT / "data/raw/new_study_2026").is_dir() and (
    PROJECT_ROOT / "outputs/new_study_2026"
).is_dir()
PUBLIC_SOURCE_CLONE = not PRIVATE_EVIDENCE_AVAILABLE


def _relative_private_path(value: Path) -> Path | None:
    try:
        relative = value.resolve(strict=False).relative_to(PROJECT_ROOT)
    except (OSError, ValueError):
        return None
    if relative.parts and relative.parts[0] in {"data", "outputs"}:
        return relative
    return None


def _missing_paths_in_module(module: ModuleType) -> list[str]:
    missing: set[str] = set()
    for _, value in vars(module).items():
        if isinstance(value, Path):
            relative = _relative_private_path(value)
            if relative is not None and not value.exists():
                missing.add(relative.as_posix())
        elif isinstance(value, str):
            normalized = value.replace("\\", "/").removeprefix("./")
            if normalized.startswith(("data/", "outputs/")):
                if not (PROJECT_ROOT / normalized).exists():
                    missing.add(normalized)
        elif isinstance(value, ModuleType):
            module_file = getattr(value, "__file__", None)
            if not module_file:
                continue
            try:
                Path(module_file).resolve().relative_to(PROJECT_ROOT)
            except (OSError, ValueError):
                continue
            for nested_value in vars(value).values():
                if isinstance(nested_value, Path):
                    relative = _relative_private_path(nested_value)
                    if relative is not None and not nested_value.exists():
                        missing.add(relative.as_posix())
                elif isinstance(nested_value, str):
                    normalized = nested_value.replace("\\", "/").removeprefix("./")
                    if normalized.startswith(("data/", "outputs/")):
                        if not (PROJECT_ROOT / normalized).exists():
                            missing.add(normalized)

    module_file = getattr(module, "__file__", None)
    if module_file:
        try:
            tree = ast.parse(Path(module_file).read_text(encoding="utf-8-sig"))
        except (OSError, SyntaxError, UnicodeError):
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if not isinstance(node, ast.Constant) or not isinstance(
                    node.value, str
                ):
                    continue
                candidate_text = node.value.replace("\\", "/").strip()
                if not candidate_text.startswith(("data/", "outputs/")):
                    continue
                if not (PROJECT_ROOT / candidate_text).exists():
                    missing.add(candidate_text)
    return sorted(missing)


# Mixed modules contain both source-only unit tests and tests that inspect a
# private evidence file. Keep the exception at test-item granularity.
MIXED_EVIDENCE_TESTS = {
    "test_indicators_semantics.py": {
        "test_authoritative_metadata_tile_bounds_and_crs": (
            "data/processed/boundaries/syria_adm.gpkg"
        )
    }
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if not PUBLIC_SOURCE_CLONE:
        return
    for item in items:
        if Path(item.module.__file__).name in PRIVATE_EVIDENCE_TEST_MODULES:
            item.add_marker(
                pytest.mark.skip(
                    reason="Asserts against private evidence snapshots excluded from the public source clone."
                )
            )
            continue
        module_name = Path(item.module.__file__).name
        mixed_tests = MIXED_EVIDENCE_TESTS.get(module_name)
        if mixed_tests is not None:
            required_path = mixed_tests.get(item.originalname)
            if required_path and not (PROJECT_ROOT / required_path).exists():
                item.add_marker(
                    pytest.mark.skip(
                        reason=(
                            "Requires private local evidence excluded from the "
                            f"public source clone: {required_path}"
                        )
                    )
                )
            continue

        missing = _missing_paths_in_module(item.module)
        if missing:
            preview = ", ".join(missing[:3])
            if len(missing) > 3:
                preview += f", and {len(missing) - 3} more"
            item.add_marker(
                pytest.mark.skip(
                    reason=(
                        "Requires private local evidence excluded from the public "
                        f"source clone: {preview}"
                    )
                )
            )
