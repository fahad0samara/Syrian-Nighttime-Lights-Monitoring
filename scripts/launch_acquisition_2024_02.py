"""
launch_acquisition_2024_02.py

Phase 4X — Local Authentication Launcher for February 2024 VIIRS Acquisition
Syrian Nighttime Lights Monitoring Project

Reads EARTHDATA_TOKEN from local .env file in the workspace root, validates it,
and executes scripts/acquire_2024_02.py passing the credential strictly through
transient process memory (environment dictionary).

Security guarantees:
- Never prints, echoes, or logs the token.
- Never passes token in CLI arguments.
- Never persists token to Windows system/user environment variables.
- Exits safely if token is missing, empty, or format-invalid without attempting downloads.
"""

import os
import sys
import subprocess

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(WORKSPACE, ".env")
TARGET_SCRIPT = os.path.join(WORKSPACE, "scripts", "acquire_2024_02.py")


def read_env_token(env_path):
    if not os.path.exists(env_path):
        return None
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, val = line.split("=", 1)
                if key.strip() == "EARTHDATA_TOKEN":
                    token = val.strip().strip("'\"")
                    return token
    return None


def main():
    print("=" * 80)
    print("PHASE 4X — SECURE FEBRUARY ACQUISITION LAUNCHER")
    print("=" * 80)

    if not os.path.exists(ENV_FILE):
        print(f"ERROR: Configuration file not found: {ENV_FILE}")
        sys.exit(1)

    token = read_env_token(ENV_FILE)

    if not token:
        print("STOP: EARTHDATA_TOKEN in .env is empty or missing.")
        sys.exit(1)

    if len(token) < 15 or " " in token:
        print(
            "ERROR: Token format invalid: token must be at least 15 characters with no spaces."
        )
        sys.exit(1)

    print("Authentication token detected in .env (valid format).")
    print(
        "Launching February acquisition with credential scoped strictly to process memory..."
    )

    env_copy = os.environ.copy()
    env_copy["EARTHDATA_TOKEN"] = token

    try:
        result = subprocess.run([sys.executable, TARGET_SCRIPT], env=env_copy)
        sys.exit(result.returncode)
    except Exception as e:
        print(f"Launcher encountered exception: {e.__class__.__name__}")
        sys.exit(1)


if __name__ == "__main__":
    main()
