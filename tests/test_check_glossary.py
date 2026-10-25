import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from scripts.check_glossary import parse_avoid_terms, check_files_for_avoid_terms

def test_parse_avoid_terms():
    content = """
    **Kompatibilitet**:
    Definisjon her.
    _Avoid_: Støtte, match, kompatibilitetsgrad

    **Eskalering**:
    Definisjon her.
    _Avoid_: Avbrytelse, feilhåndtering, overføring
    """
    terms = parse_avoid_terms(content)
    assert "match" in terms
    assert "støtte" in terms
    assert "overføring" in terms
    assert "avbrytelse" in terms

def test_check_files_clean():
    # Verify app.py and src/ are currently clean of avoid terms
    root = Path(__file__).resolve().parent.parent
    violations = check_files_for_avoid_terms(
        search_dirs=[root / "src", root / "app.py"],
        glossary_path=root / "GLOSSARY.md",
    )
    assert violations == [], f"Found glossary violations: {violations}"
