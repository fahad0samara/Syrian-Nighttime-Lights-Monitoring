from pathlib import Path
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import hashlib
import json
import h5py


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


ROOT = Path(r".")
ENV = ROOT / ".env"
OUT = ROOT / "data/raw/noaa20_vj146a3"
MANIFEST = (
    ROOT
    / "data/readiness/project_closure_2026_11/noaa20_vj146a3_2025_05_acquisition_manifest.json"
)
BASE = "https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5200/VJ146A3/2025/121"
FILES = [
    "VJ146A3.A2025121.h21v05.002.2026064133413.h5",
    "VJ146A3.A2025121.h22v05.002.2026064133415.h5",
]


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_token():
    values = {}
    for line in ENV.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    token = values.get("EARTHDATA_TOKEN", "")
    if not token:
        raise RuntimeError("Existing EARTHDATA_TOKEN was not found in .env")
    return token


def request(url, token, method="GET"):
    return Request(
        url,
        method=method,
        headers={
            "Authorization": "Bearer " + token,
            "User-Agent": "SyrianNightLightsClosureAudit/1.0",
        },
    )


def preflight_outputs(out_dir: Path, manifest_path: Path, filenames: list[str]) -> None:
    if manifest_path.exists():
        raise RuntimeError(
            f"Refusing to overwrite existing acquisition manifest: {manifest_path}"
        )
    if out_dir.exists():
        if not out_dir.is_dir():
            raise RuntimeError(f"Acquisition output path is not a directory: {out_dir}")
        existing = sorted(path.name for path in out_dir.iterdir())
        if existing:
            raise RuntimeError(
                f"Refusing to reuse non-empty acquisition output directory: {out_dir}; "
                f"existing entries: {existing}"
            )
    for filename in filenames:
        target = out_dir / filename
        partial = out_dir / (filename + ".part")
        if target.exists() or partial.exists():
            raise RuntimeError(
                f"Refusing to overwrite existing acquisition output: {target}"
            )


def promote_no_overwrite(part: Path, dest: Path) -> None:
    """Atomically create the final name without replacing an existing file."""
    try:
        dest.hardlink_to(part)
    except FileExistsError:
        raise RuntimeError(
            f"Refusing to overwrite existing final destination: {dest}"
        ) from None
    except OSError as exc:
        raise RuntimeError(
            f"Safe no-overwrite promotion failed; partial file retained: {part}"
        ) from exc
    part.unlink()


def write_manifest_exclusive(manifest_path: Path, payload: dict) -> None:
    """Create the acquisition manifest only if its fixed path is still absent."""
    try:
        with manifest_path.open("x", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2)
    except FileExistsError:
        raise RuntimeError(
            f"Refusing to overwrite existing acquisition manifest: {manifest_path}"
        ) from None


def main():
    preflight_outputs(OUT, MANIFEST, FILES)
    OUT.mkdir(parents=True, exist_ok=True)
    token = read_token()
    entries = []
    for name in FILES:
        url = f"{BASE}/{name}"
        dest = OUT / name
        part = OUT / (name + ".part")
        with urlopen(request(url, token, "HEAD"), timeout=45) as response:
            expected = int(response.headers.get("Content-Length", "0"))
            last_modified = response.headers.get("Last-Modified")
            if response.status != 200 or expected <= 0:
                raise RuntimeError(
                    f"Unexpected HEAD response for {name}: {response.status}"
                )
        if dest.exists():
            if dest.stat().st_size != expected:
                raise RuntimeError(
                    f"Existing file has unexpected size; refusing overwrite: {dest}"
                )
        else:
            if part.exists():
                raise RuntimeError(
                    f"Partial file already exists; refusing overwrite: {part}"
                )
            req = request(url, token, "GET")
            downloaded = 0
            try:
                response = build_opener(NoRedirect()).open(req, timeout=120)
            except HTTPError as exc:
                location = exc.headers.get("Location", "")
                if (
                    exc.code in (301, 302, 303, 307, 308)
                    and "/profiles/licenses/" in location
                ):
                    raise RuntimeError(
                        "NASA LAADS returned a license-acceptance redirect. "
                        "The script will not accept legal terms on the user's behalf; "
                        "no file was downloaded. User acceptance is required before retry."
                    ) from None
                raise
            with response, part.open("xb") as out:
                while True:
                    block = response.read(8 * 1024 * 1024)
                    if not block:
                        break
                    out.write(block)
                    downloaded += len(block)
            if downloaded != expected or part.stat().st_size != expected:
                raise RuntimeError(
                    f"Size mismatch for {name}: downloaded={downloaded}, expected={expected}"
                )
            promote_no_overwrite(part, dest)
        with h5py.File(dest, "r") as h:
            attrs = {}
            for key in [
                "ShortName",
                "PlatformShortName",
                "VersionID",
                "RangeBeginningDate",
                "RangeEndingDate",
                "ProductionTime",
            ]:
                value = h.attrs.get(key, "")
                if isinstance(value, bytes):
                    value = value.decode("utf-8", "replace")
                attrs[key] = str(value)
            ds = h["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"]
            required = [
                "AllAngle_Composite_Snow_Free",
                "AllAngle_Composite_Snow_Free_Quality",
                "AllAngle_Composite_Snow_Free_Num",
                "AllAngle_Composite_Snow_Covered",
                "AllAngle_Composite_Snow_Covered_Quality",
                "AllAngle_Composite_Snow_Covered_Num",
                "DNB_Platform",
            ]
            missing = [key for key in required if key not in ds]
            if missing:
                raise RuntimeError(f"Missing required datasets in {name}: {missing}")
            if attrs["ShortName"] != "VJ146A3" or attrs["VersionID"] != "002":
                raise RuntimeError(f"Unexpected product/version metadata: {attrs}")
            if (
                "JPSS1" not in attrs["PlatformShortName"].upper()
                and "NOAA" not in attrs["PlatformShortName"].upper()
            ):
                raise RuntimeError(f"Unexpected platform metadata: {attrs}")
        entries.append(
            {
                "filename": name,
                "url": url,
                "size_bytes": dest.stat().st_size,
                "sha256": sha256(dest),
                "last_modified_http": last_modified,
                "metadata": attrs,
                "datasets_checked": required,
            }
        )
        print(name, "verified", dest.stat().st_size, "bytes", flush=True)
    manifest = {
        "product": "VJ146A3",
        "collection": "002",
        "platform": "NOAA-20 / JPSS-1",
        "month": "2025-05",
        "tiles": ["h21v05", "h22v05"],
        "source": "NASA LAADS DAAC ArchiveSet 5200",
        "acquired_using_existing_earthdata_token": True,
        "new_account_created": False,
        "files": entries,
        "limitations": [
            "This is a one-month paired platform pilot, not a full cross-platform calibration.",
            "Same nominal monthly period and tile grid do not eliminate overpass-time, observation-sampling, or algorithm differences.",
        ],
    }
    write_manifest_exclusive(MANIFEST, manifest)
    print(
        "MANIFEST", str(MANIFEST.relative_to(ROOT)), "files", len(entries), flush=True
    )


if __name__ == "__main__":
    main()
