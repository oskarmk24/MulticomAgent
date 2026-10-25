#!/usr/bin/env python3
"""Linter to verify that code and UI files do not contain forbidden terms from GLOSSARY.md."""
import re
import sys
from pathlib import Path
from typing import Sequence

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_GLOSSARY_PATH = ROOT_DIR / "GLOSSARY.md"

def parse_avoid_terms(glossary_text: str) -> list[str]:
    """Extract all forbidden terms listed in _Avoid_: lines."""
    avoid_terms = []
    for line in glossary_text.splitlines():
        line_clean = line.strip()
        if line_clean.startswith("_Avoid_:"):
            terms_part = line_clean.replace("_Avoid_:", "").strip()
            for term in terms_part.split(","):
                cleaned = term.strip().lower()
                if cleaned:
                    avoid_terms.append(cleaned)
    return avoid_terms


def check_files_for_avoid_terms(
    search_dirs: Sequence[Path],
    glossary_path: Path = DEFAULT_GLOSSARY_PATH,
) -> list[dict[str, str | int]]:
    """Scan given files or directories for occurrences of avoid terms."""
    if not glossary_path.exists():
        return []

    glossary_text = glossary_path.read_text(encoding="utf-8")
    avoid_terms = parse_avoid_terms(glossary_text)
    if not avoid_terms:
        return []

    # Build regex patterns for whole words where possible
    patterns = [(term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)) for term in avoid_terms]

    violations = []
    files_to_scan: list[Path] = []

    for item in search_dirs:
        if item.is_file():
            files_to_scan.append(item)
        elif item.is_dir():
            for p in item.rglob("*.py"):
                # Ignore caches and virtual environments
                if any(ignored in p.parts for ignored in [".venv", "__pycache__", ".pytest_cache"]):
                    continue
                files_to_scan.append(p)

    for file_path in files_to_scan:
        try:
            content = file_path.read_text(encoding="utf-8")
        except Exception:
            continue

        for line_num, line in enumerate(content.splitlines(), start=1):
            # Skip python comments
            line_code = line.split("#")[0]
            for term, pattern in patterns:
                if pattern.search(line_code):
                    violations.append({
                        "file": str(file_path.relative_to(ROOT_DIR) if file_path.is_relative_to(ROOT_DIR) else file_path),
                        "line": line_num,
                        "term": term,
                        "text": line.strip(),
                    })

    return violations


def main():
    targets = [ROOT_DIR / "src", ROOT_DIR / "app.py"]
    violations = check_files_for_avoid_terms(targets)

    if violations:
        print(f"FEIL: Fant {len(violations)} brudd på ordlisten i GLOSSARY.md:\n")
        for v in violations:
            print(f"  {v['file']}:{v['line']} - Forbudt ord '{v['term']}':")
            print(f"    {v['text']}\n")
        sys.exit(1)
    else:
        print("OK: Ingen brudd på GLOSSARY.md funnet i kildekoden.")
        sys.exit(0)


if __name__ == "__main__":
    main()
