"""Pack the report into one self-contained zip for an online LaTeX editor
(Prism, Overleaf). Run shrink_figures.py first.

The zip holds the .tex/.bib sources, assets/ and a figures/ folder: resized
photos from figures-small/ plus the PNG screenshots from ../figures/.
preamble.tex already looks in figures/, so nothing needs editing after upload.
Compiler on the website: XeLaTeX, main document main.tex.

Usage:  python report/make_prism_zip.py   ->  report/silversense-report.zip
"""
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "silversense-report.zip"
SMALL = HERE / "figures-small"
FIGS = HERE.parent / "figures"


def main() -> None:
    files: dict[str, Path] = {}
    for name in ("main.tex", "preamble.tex"):
        files[name] = HERE / name
    for folder in ("frontmatter", "chapters", "backmatter", "assets"):
        for p in sorted((HERE / folder).rglob("*")):
            if p.is_file():
                files[p.relative_to(HERE).as_posix()] = p
    for p in sorted(FIGS.iterdir()):
        if not p.is_file():
            continue
        small = SMALL / p.name
        files[f"figures/{p.name}"] = small if small.exists() else p

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, src in files.items():
            z.write(src, arc)
    print(f"{len(files)} files -> {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
