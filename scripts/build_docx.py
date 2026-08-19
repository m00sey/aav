#!/usr/bin/env python3
"""Build .docx versions of the durable docs.

Renders each ```mermaid block to a PNG (via npx @mermaid-js/mermaid-cli, using
the repo's diagram config/theme) and substitutes an image reference before
handing the markdown to pandoc. Output lands in artifacts/docx/.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = [
    ROOT / "docs" / "signing-a-pdf-with-vlei-keys.md",
    ROOT / "docs" / "implementation-guide.md",
]
OUT = ROOT / "artifacts" / "docx"
MERMAID_CONFIG = ROOT / "docs" / "diagrams" / "mermaid-config.json"

MERMAID_RE = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)


def render_mermaid(source: str, png: Path) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".mmd", delete=False) as f:
        f.write(source)
        mmd = f.name
    cmd = ["npx", "-y", "@mermaid-js/mermaid-cli", "-i", mmd, "-o", str(png),
           "-b", "white", "--scale", "2"]
    if MERMAID_CONFIG.exists():
        cmd += ["-c", str(MERMAID_CONFIG)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def build(doc: Path) -> Path:
    workdir = OUT / doc.stem
    workdir.mkdir(parents=True, exist_ok=True)
    text = doc.read_text()

    count = 0

    def replace(match: re.Match) -> str:
        nonlocal count
        count += 1
        png = workdir / f"diagram-{count}.png"
        render_mermaid(match.group(1), png)
        return f"![Diagram {count}]({png})"

    text = MERMAID_RE.sub(replace, text)

    prepared = workdir / doc.name
    prepared.write_text(text)
    docx = OUT / f"{doc.stem}.docx"
    subprocess.run(
        ["pandoc", str(prepared), "-o", str(docx),
         "--from", "gfm", "--resource-path", str(workdir)],
        check=True, capture_output=True, text=True,
    )
    print(f"{doc.name}: {count} diagram(s) -> {docx.relative_to(ROOT)}")
    return docx


def main() -> int:
    missing = [d for d in DOCS if not d.exists()]
    if missing:
        for d in missing:
            print(f"missing: {d}", file=sys.stderr)
        return 1
    for doc in DOCS:
        build(doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
