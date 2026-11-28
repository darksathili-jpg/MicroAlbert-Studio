"""Write or verify reproducibility hashes for phase evidence."""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def phase_hashes(directory):
    lines = []
    for path in sorted(directory.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.name != "SHA256SUMS":
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            lines.append(f"{digest}  {path.relative_to(ROOT).as_posix()}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", nargs="+", choices=["P0", "P1", "P2", "P3"])
    parser.add_argument("--verify", action="store_true")
    options = parser.parse_args()
    status = 0
    for phase in options.phase:
        directory = ROOT / "evidence" / phase
        path = directory / "SHA256SUMS"
        expected = phase_hashes(directory)
        if expected == "\n":
            print(f"FAIL {phase} aucune preuve.")
            status = 1
            continue
        if options.verify:
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                print(f"FAIL {phase} empreintes des preuves.")
                status = 1
                continue
            print(f"PASS {phase} empreintes des preuves.")
        else:
            path.write_text(expected, encoding="utf-8")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
