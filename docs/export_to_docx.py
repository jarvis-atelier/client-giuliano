"""Convierte los 3 documentos markdown a .docx con pandoc (vía pypandoc_binary).

Las imágenes referenciadas con `![alt](screens/xx.png)` quedan **embebidas**
en el .docx, no como link externo.

Uso:
    cd D:\\repo\\00-omar\\GIULIANO
    .venv\\Scripts\\activate
    python docs/export_to_docx.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pypandoc

DOCS_DIR = Path(__file__).resolve().parent

DOCS = [
    ("MANUAL_USUARIO.md", "MANUAL_USUARIO.docx"),
    ("PRESENTACION_NOTEBOOKLM.md", "PRESENTACION_NOTEBOOKLM.docx"),
    ("VIDEO_GUION_NOTEBOOKLM.md", "VIDEO_GUION_NOTEBOOKLM.docx"),
    ("PUNTO_DE_PARTIDA.md", "PUNTO_DE_PARTIDA.docx"),
    ("ANALISIS_MERCADO.md", "ANALISIS_MERCADO.docx"),
    ("GAPS_PARA_PRODUCCION.md", "GAPS_PARA_PRODUCCION.docx"),
]


def main() -> None:
    print(f"Convirtiendo markdown -> docx en {DOCS_DIR}\n")

    for src, dst in DOCS:
        src_path = DOCS_DIR / src
        dst_path = DOCS_DIR / dst
        if not src_path.exists():
            print(f"  ! {src} no existe, salteando")
            continue

        # `--resource-path` le dice a pandoc dónde resolver imágenes relativas.
        extra_args = [
            f"--resource-path={DOCS_DIR}",
            "--toc",
            "--toc-depth=2",
            "--standalone",
        ]

        pypandoc.convert_file(
            str(src_path),
            "docx",
            outputfile=str(dst_path),
            extra_args=extra_args,
        )
        size_kb = dst_path.stat().st_size / 1024
        print(f"  v {dst} ({size_kb:.1f} KB)")

    print(f"\nListo. Archivos en {DOCS_DIR}")


if __name__ == "__main__":
    sys.exit(main() or 0)
