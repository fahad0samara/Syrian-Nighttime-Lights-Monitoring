import os
import json
import hashlib
from datetime import datetime, timezone

R = r"."
D = os.path.join(R, "data", "readiness", "2025_05", "phase_4dr_1_2_recheck")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()


def main() -> None:
    manifest_path = os.path.join(D, "manifest.json")
    sidecar_path = os.path.join(D, "sha256_manifest.txt")
    backup_path = os.path.join(D, "manifest.pre_finalize_20261203.json")
    sidecar_backup = os.path.join(D, "sha256_manifest.pre_finalize_20261203.txt")
    if os.path.exists(backup_path) or os.path.exists(sidecar_backup):
        raise FileExistsError("Refusing to overwrite pre-finalization manifest backups")
    if not os.path.isdir(D):
        raise FileNotFoundError(D)
    if os.path.isfile(manifest_path):
        with open(manifest_path, "rb") as src, open(backup_path, "xb") as dst:
            dst.write(src.read())
    if os.path.isfile(sidecar_path):
        with open(sidecar_path, "rb") as src, open(sidecar_backup, "xb") as dst:
            dst.write(src.read())
    m = {
        "phase": "Phase4DR.1.2",
        "status": "CORRECTED_WITH_LIMITATIONS",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "outputs": {},
    }
    for n in sorted(os.listdir(D)):
        if n not in ("manifest.json", "sha256_manifest.txt"):
            p = os.path.join(D, n)
            m["outputs"][n] = {"bytes": os.path.getsize(p), "sha256": sha(p)}
    with open(os.path.join(D, "manifest.json"), "w", encoding="utf8") as f:
        json.dump(m, f, indent=2)
    with open(os.path.join(D, "sha256_manifest.txt"), "w", encoding="utf8") as f:
        for n in sorted(os.listdir(D)):
            if n != "sha256_manifest.txt":
                f.write(f"{sha(os.path.join(D, n))}  {n}\n")
    print("Manifest and SHA-256 inventory regenerated.")
    for n in sorted(os.listdir(D)):
        p = os.path.join(D, n)
        print(n, os.path.getsize(p), sha(p))


if __name__ == "__main__":
    main()
