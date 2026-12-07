from pathlib import Path


def test_boundary_reports_distinguish_historical_and_current_hashes():
    old_hash = "11697016ee97074a1e3fa77dba7d65cfc876b2dfd6e31f259fd40e6d0ded8d11"
    current_hash = "77464f1f0a749c8aba38d5235c201bb643346d6181b8759ed7e7895932423dcd"
    stale_claim = "verified unchanged (" + old_hash + ")"
    for name in ("acquire_2024_01.py", "verify_earthdata_access.py"):
        content = (Path(__file__).resolve().parents[1] / "scripts" / name).read_text(
            encoding="utf-8"
        )
        assert old_hash in content
        assert current_hash in content
        assert stale_claim not in content
        assert "Historical Boundary Baseline" in content
