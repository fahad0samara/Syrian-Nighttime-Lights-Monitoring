import pandas as pd

from scripts.summarize_earthcare_viirs_three_pass_collocation_20261206 import (
    summarize_profile_frame,
)


def test_three_pass_profile_summary_counts_two_platform_time_match():
    frame = pd.DataFrame(
        {
            "dust_profile": [True, False, True, False],
            "snpp_a1_time_delta_min": [2.0, 8.0, 16.0, 30.0],
            "noaa20_a1_time_delta_min": [12.0, 20.0, 4.0, 50.0],
            "snpp_a1_distance_m": [100.0, 200.0, 300.0, 400.0],
            "noaa20_a1_distance_m": [110.0, 210.0, 310.0, 410.0],
            "snpp_a1_radiance": [1.0, 2.0, 3.0, 4.0],
            "noaa20_a1_radiance": [0.8, 1.8, 2.8, 3.8],
            "snpp_a2_mandatory_quality_flag": [0, 0, 1, 0],
            "noaa20_a2_mandatory_quality_flag": [0, 0, 0, 1],
            "snpp_a2_corrected_ntl": [1.0, 2.0, 3.0, 4.0],
            "noaa20_a2_corrected_ntl": [0.9, 1.9, 2.9, 3.9],
        }
    )
    result = summarize_profile_frame(frame)
    assert result["snpp_a1_time"]["within_15_minutes"] == 2
    assert result["noaa20_a1_time"]["within_15_minutes"] == 2
    assert result["both_platforms_within_15_minutes"] == 1
    assert result["a2_both_platforms_qa0_profiles"] == 2


def test_three_pass_summary_keeps_dust_and_non_dust_medians_separate():
    frame = pd.DataFrame(
        {
            "dust_profile": [True, False],
            "snpp_a1_time_delta_min": [3.0, 4.0],
            "noaa20_a1_time_delta_min": [25.0, 26.0],
            "snpp_a1_distance_m": [150.0, 160.0],
            "noaa20_a1_distance_m": [155.0, 165.0],
            "snpp_a1_radiance": [1.0, 2.0],
            "noaa20_a1_radiance": [0.5, 1.5],
            "snpp_a2_mandatory_quality_flag": [0, 0],
            "noaa20_a2_mandatory_quality_flag": [0, 0],
            "snpp_a2_corrected_ntl": [2.0, 3.0],
            "noaa20_a2_corrected_ntl": [1.0, 2.0],
        }
    )
    result = summarize_profile_frame(frame)
    assert result["a1_noaa20_minus_snpp_median_by_class"] == {
        "False": -0.5,
        "True": -0.5,
    }
    assert result["a2_noaa20_minus_snpp_median_both_qa0_by_class"] == {
        "False": -1.0,
        "True": -1.0,
    }
