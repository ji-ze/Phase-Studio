#!/usr/bin/env python3
"""Render the deterministic Project B morning-report input; no process or network actions."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json"


def render(data: dict) -> str:
    lines = [
        "# Project B — aktuální reportovací vstup", "",
        f"- Poslední ověření: {data['last_verified_at']}",
        f"- Stale: {'ANO' if data['stale'] else 'NE'}",
        f"- Etapa: {data['stage']}; release ready: {'ANO' if data['release_ready'] else 'NE'}",
        f"- Branch/HEAD: {data['branch']} / {data['head']}",
        f"- Direktiva: `{data['directive']['path']}`", f"  SHA-256: `{data['directive']['sha256']}`",
        f"- Fronta: `{data['queue']}`", "", "## Nově od předchozího ranního reportu",
    ]
    lines += [f"- {item}" for item in data["new_since_previous_morning_report"]]
    lines += ["", "## Ověřená evidence"] + [f"- `{item}`" for item in data["verified_evidence"]]
    lines += ["", "## Buildy a produkce"]
    for name, build in data["builds"].items():
        lines.append(f"- {name}: `{build['path']}`")
        if "sha256" in build:
            lines.append(f"  SHA-256: `{build['sha256']}`")
        else:
            lines.append("  SHA-256: nevztahuje se na adresář (viz manifest jednotlivých souborů)")
        if "native_full_workflow_verified" in build:
            lines.append(f"  Nativní plná workflow ověřena: {'ANO' if build['native_full_workflow_verified'] else 'NE'}")
        if "unchanged" in build:
            lines.append(f"  Beze změny: {'ANO' if build['unchanged'] else 'NE'}")
    lines += ["", "## Otevřené P0"] + [f"- {item}" for item in data["open_p0"]]
    lines += ["", "## Explicitně netvrdit"] + [f"- {item}" for item in data["explicitly_not_claimed"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    data = json.loads(raw)
    required = {"last_verified_at", "stale", "new_since_previous_morning_report", "open_p0", "builds"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"Missing checkpoint fields: {sorted(missing)}")
    text = render(data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(json.dumps({"output": str(args.output), "input_sha256": hashlib.sha256(raw).hexdigest(), "stale": data["stale"], "open_p0": len(data["open_p0"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
