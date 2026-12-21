"""La web se genera entera y la versión es la misma en todas partes."""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "web"))

import generar  # noqa: E402

from pantallas import ajustes  # noqa: E402


def test_la_version_es_una_sola():
    v = (RAIZ / "VERSION").read_text().strip()
    assert v == ajustes.VERSION
    assert f'version = "{v}"' in (RAIZ / "pyproject.toml").read_text()
    assert f"## {v} " in (RAIZ / "CHANGELOG.md").read_text()


def test_todo_lo_que_enlaza_la_web_existe(tmp_path):
    generar.generar(tmp_path / "w")
    t = (tmp_path / "w" / "index.html").read_text(encoding="utf-8")
    css = (tmp_path / "w" / "estilo.css").read_text(encoding="utf-8")
    rutas = re.findall(r'(?:src|href)="([^"#]+)"', t) + re.findall(r'url\("([^"]+)"\)', css)
    for r in rutas:
        if not r.startswith("https://"):
            assert not r.startswith("/"), r
            assert (tmp_path / "w" / r).exists(), r
    ids = set(re.findall(r'\bid="([^"]+)"', t))
    assert all(a in ids for a in re.findall(r'href="#([^"]+)"', t))


def test_la_web_no_carga_nada_de_fuera():
    t = generar.pagina()
    assert not re.findall(r'(?:src|<link rel="stylesheet" href)="https?://', t)
