import pandas as pd

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
EVIDENCE = (
    ROOT
    / "data/readiness/project_closure_2026_11/ims_valid_date_alignment_review_2026_12_06"
)


def test_ims_daily_valid_date_is_one_day_after_source_filename_date():
    daily = pd.read_csv(
        EVIDENCE / "ims_syria_governorate_daily_4km_2023_2025_valid_dates.csv"
    )
    source = pd.to_datetime(daily["source_filename_date"])
    valid = pd.to_datetime(daily["valid_date"])
    assert len(daily) == 1624
    assert ((valid - source).dt.days == 1).all()
    assert (daily["valid_month"] == valid.dt.strftime("%Y-%m")).all()


def test_targeted_ims_files_are_not_mislabeled_as_same_day_matches():
    crosswalk = pd.read_csv(
        EVIDENCE / "ims_missing_mod10a1f_dates_governorate_crosscheck_valid_dates.csv"
    )
    assert len(crosswalk) == 56
    assert not crosswalk["same_day_valid_date_match"].astype(bool).any()
    assert (
        (
            pd.to_datetime(crosswalk["ims_valid_date"])
            - pd.to_datetime(crosswalk["mod10a1f_zero_direct_reference_date"])
        )
        .dt.days.eq(1)
        .all()
    )


def test_valid_month_reaggregation_preserves_grid_and_moves_february_month_end_samples():
    monthly = pd.read_csv(
        EVIDENCE / "ims_syria_governorate_monthly_4km_2023_2025_valid_months.csv"
    )
    assert len(monthly) == 406
    counts = monthly.groupby("month")["sample_dates"].first().to_dict()
    assert counts["2023-02"] == 3
    assert counts["2023-03"] == 5
    assert counts["2025-02"] == 3
    assert counts["2025-03"] == 5
    assert all(
        count == 4
        for month, count in counts.items()
        if month not in {"2023-02", "2023-03", "2025-02", "2025-03"}
    )
