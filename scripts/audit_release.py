"""Automated Phase 10 Security, License & Hygiene Audit for AI Music Studio V2."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FORBIDDEN_CORE_PKGS = {"pedalboard", "matchering", "praat-parselmouth", "essentia", "pyrubberband"}
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{20,}|AIza[0-9A-Za-z_\-]{25,})")
FORBIDDEN_TRACKED_EXTS = {".wav", ".mp3", ".flac", ".sqlite", ".pt", ".pth", ".ckpt", ".onnx", ".key", ".pem"}


def main() -> int:
    issues: list[str] = []

    # 1. Core .venv GPL/AGPL package check
    installed = {d.metadata["Name"].lower(): d.version for d in metadata.distributions() if d.metadata["Name"]}
    bad_pkgs = sorted(FORBIDDEN_CORE_PKGS & set(installed.keys()))
    if bad_pkgs:
        issues.append(f"Forbidden GPL/AGPL packages in core .venv: {bad_pkgs}")

    # 2. Check all tracked git files for secrets, forbidden binaries, and shell=True
    tracked = subprocess.check_output(["git", "ls-files"], cwd=REPO, text=True).splitlines()
    for rel in tracked:
        p = REPO / rel
        if not p.is_file():
            continue
        if p.suffix.lower() in FORBIDDEN_TRACKED_EXTS:
            issues.append(f"Forbidden binary/secret file tracked in git: {rel}")
        if p.suffix.lower() in {".py", ".ts", ".tsx", ".cjs", ".js", ".json", ".md"} and "test_" not in p.name:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if SECRET_RE.search(txt):
                issues.append(f"Possible hardcoded secret in {rel}")
            if p.suffix == ".py" and "shell=True" in txt and p.name != "audit_release.py":
                issues.append(f"subprocess shell=True found in {rel}")

    report = {
        "core_package_count": len(installed),
        "tracked_file_count": len(tracked),
        "forbidden_core_packages_found": bad_pkgs,
        "issues": issues,
        "passed": len(issues) == 0,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
