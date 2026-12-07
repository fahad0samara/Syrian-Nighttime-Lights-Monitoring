from scripts.build_temporal_diagnostics_29_months import schema_comparison


def test_same_source_schema_is_only_a_structural_match():
    match, note = schema_comparison("metrics_S03", "metrics_S03")
    assert match is True
    assert "does not prove" in note
    assert "scientific" in note


def test_different_source_schema_is_flagged_without_claiming_method_break():
    match, note = schema_comparison("metrics_S04", "metrics_S03")
    assert match is False
    assert "header layout differs" in note
    assert "does not prove a" in note
    assert "measurement break" in note


def test_missing_source_schema_is_not_treated_as_match():
    match, note = schema_comparison("", "metrics_S03")
    assert match is None
    assert "not assessed" in note
