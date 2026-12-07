"""
launch_acquisition.py

Phase 4U.3 — Local Authentication Launcher for January 2024 VIIRS Acquisition
Syrian Nighttime Lights Monitoring Project

Reads EARTHDATA_TOKEN from local .env file in the workspace root, validates it,
and executes scripts/acquire_2024_01.py passing the credential strictly through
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
TARGET_SCRIPT = os.path.join(WORKSPACE, "scripts", "acquire_2024_01.py")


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
    print("PHASE 4U.3 — SECURE ACQUISITION LAUNCHER")
    print("=" * 80)

    if not os.path.exists(ENV_FILE):
        print(f"ERROR: Configuration file not found: {ENV_FILE}")
        print(
            "Please create .env in the project root containing: EARTHDATA_TOKEN=<your_token>"
        )
        sys.exit(1)

    token = read_env_token(ENV_FILE)

    if not token:
        print("STOP: EARTHDATA_TOKEN in .env is empty or missing.")
        print("Please enter your NASA Earthdata Bearer Token into .env locally:")
        print("  EARTHDATA_TOKEN=your_actual_token_here")
        print("Do not attempt acquisition until a valid token is configured.")
        sys.exit(1)

    if len(token) < 15 or " " in token:
        print(
            "ERROR: Token format invalid: token must be at least 15 characters with no spaces."
        )
        print(
            "Please verify the EARTHDATA_TOKEN in .env and remove any extraneous whitespace."
        )
        sys.exit(1)

    print("Authentication token detected in .env (valid format).")
    print("Launching acquisition with credential scoped strictly to process memory...")

    # Pass credential only in transient process environment
    env_copy = os.environ.copy()
    env_copy["EARTHDATA_TOKEN"] = token

    try:
        # Run reviewed downloader
        result = subprocess.run([sys.executable, TARGET_SCRIPT], env=env_copy)
        sys.exit(result.returncode)
    except Exception as e:
        print(f"Launcher encountered exception: {e.__class__.__name__}")
        sys.exit(1)


if __name__ == "__main__":
    main()
