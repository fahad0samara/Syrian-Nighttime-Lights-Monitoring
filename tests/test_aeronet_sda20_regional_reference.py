from pathlib import Path

import pytest
import pandas as pd

from scripts import acquire_aeronet_sda20_regional_reference_20261205 as aeronet


def _sample_text():
    return "\n".join([
        "AERONET Data Download (Version 3 Direct Sun)",
        "AERONET Version 3; SDA Version 4.1",
        "Version 3: SDA Retrieval Level 2.0",
        "The following data are automatically cloud cleared and quality assured.",
        "Contact: AERONET principal investigators",
        "AERONET_Site,AERONET_Site_Name,Date_(dd:mm:yyyy),Time_(hh:mm:ss),Site_Latitude(Degrees),Site_Longitude(Degrees),Coarse_Mode_AOD_500nm[tau_c],Fine_Mode_AOD_500nm[tau_f],Total_AOD_500nm[tau_a],Data_Quality_Level,",
        "Nicosia,Nicosia Site,01:01:2023,12:00:00,35.14,33.38,0.12,0.08,0.20,lev20,",
        "Nicosia,Nicosia Site,31:12:2022,12:00:00,35.14,33.38,0.10,0.07,0.17,lev20,",
        "Nicosia,Nicosia Site,02:01:2023,12:00:00,35.14,33.38,0.15,0.09,0.24,lev15,",
    ])


def test_parse_sda20_filters_period_and_level2():
    frame, meta = aeronet.parse_aeronet_sda20_text(_sample_text())
    assert len(frame) == 1
    assert frame.iloc[0]["date"] == "2023-01-01"
    assert frame.iloc[0]["coarse_mode_aod_500nm"] == pytest.approx(0.12)
    assert frame.iloc[0]["data_quality_level"] == "lev20"
    assert meta["sda_version"] == "4.1"


def test_find_column_prefers_observation_over_rmse_and_count_columns():
    columns = ["Total_AOD_500nm[tau_a]", "2nd_Order_Reg_Fit_Error-Total_AOD_500nm[regression_dtau_a]", "N[Total_AOD_500nm[tau_a]]"]
    assert aeronet._find_column(columns, "Total_AOD_500nm") == columns[0]


def test_parse_sda20_masks_minus_999_and_flags_other_negative_values():
    sentinel_text = _sample_text().replace("0.12,0.08,0.20", "-999,0.08,0.20")
    sentinel_frame, sentinel_meta = aeronet.parse_aeronet_sda20_text(sentinel_text)
    assert pd.isna(sentinel_frame.iloc[0]["coarse_mode_aod_500nm"])
    assert sentinel_meta["missing_sentinel_counts"]["coarse_mode_aod_500nm"] == 1

    negative_text = _sample_text().replace("0.12,0.08,0.20", "-0.02,0.08,0.20")
    negative_frame, negative_meta = aeronet.parse_aeronet_sda20_text(negative_text)
    assert negative_frame.iloc[0]["coarse_mode_aod_500nm"] == pytest.approx(-0.02)
    assert not bool(negative_frame.iloc[0]["coarse_mode_aod_nonnegative"])
    assert negative_meta["negative_value_counts"]["coarse_mode_aod_500nm"] == 1


def test_parse_sda20_rejects_non_level2_source():
    text = _sample_text().replace("SDA Retrieval Level 2.0", "SDA Retrieval Level 1.5")
    with pytest.raises(ValueError, match="Level 2.0"):
        aeronet.parse_aeronet_sda20_text(text)


def test_acquire_refuses_existing_outputs_before_network(tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    (output / aeronet.OUTPUT_NAMES[0]).write_text("preserve", encoding="utf-8")

    def forbidden_request(*args, **kwargs):
        raise AssertionError("network must not be called when an output exists")

    with pytest.raises(FileExistsError, match="Refusing to overwrite existing AERONET output set"):
        aeronet.acquire(output_dir=output, request_get=forbidden_request)
    assert (output / aeronet.OUTPUT_NAMES[0]).read_text(encoding="utf-8") == "preserve"
