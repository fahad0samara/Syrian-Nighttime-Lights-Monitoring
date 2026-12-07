from pathlib import Path
import json
import hashlib

root = Path(r".")
out = root / "data/readiness/2025_04/phase_4do_7_corrected_reports"


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main() -> None:
    manifest_path = out / "manifest.json"
    sidecar_path = out / "sha256_manifest.txt"
    backups = (
        out / "manifest.pre_finalize_20261203.json",
        out / "sha256_manifest.pre_finalize_20261203.txt",
    )
    if any(p.exists() for p in backups):
        raise FileExistsError("Refusing to overwrite pre-finalization manifest backups")
    if not manifest_path.is_file():
        raise FileNotFoundError(manifest_path)
    backups[0].write_bytes(manifest_path.read_bytes())
    if sidecar_path.exists():
        backups[1].write_bytes(sidecar_path.read_bytes())
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    for x in m["output_files"]:
        p = out / x["path"]
        x["bytes"] = p.stat().st_size
        x["sha256"] = sha(p)
    (out / "manifest.json").write_text(
        json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = []
    for x in m["output_files"]:
        lines.append(f"{x['sha256']}  {x['path']}")
    lines.append(f"{sha(out / 'manifest.json')}  manifest.json")
    (out / "sha256_manifest.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # Verify all outputs and source hashes.
    for x in m["output_files"]:
        p = out / x["path"]
        assert p.stat().st_size == x["bytes"] and sha(p) == x["sha256"]
    for x in m["source_files"]:
        p = root / x["path"]
        assert p.stat().st_size == x["bytes"] and sha(p) == x["sha256"]
    a = (out / "phase_4do_1_independent_audit_report_CORRECTED.md").read_text(
        encoding="utf-8"
    )
    v = (out / "phase_4do_validation_report_CORRECTED.md").read_text(encoding="utf-8")
    assert "Documented Limitations**: 5" in a and "Verified Audit Pass Items**: 14" in a
    assert (
        "geographic tracking pixel" in a
        and "Industrial Target" not in a
        and "Refinery Target" not in a
    )
    assert "Q0 (Good)" in v and "Q0 (High Quality)" not in v
    assert "historical processing status only" in v
    print(
        "PASS: outputs and source hashes verified; corrected labels and historical-status qualification confirmed."
    )
    print(
        "Output files:", len(m["output_files"]), "Source files:", len(m["source_files"])
    )


if __name__ == "__main__":
    main()
