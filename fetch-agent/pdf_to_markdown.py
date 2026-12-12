"""Convert PDFs to Markdown with LlamaParse before submitting quotes for comparison."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


def parse_pdf(client, pdf: Path) -> str:
    uploaded = client.files.create(file=str(pdf), purpose="parse")
    result = client.parsing.parse(
        file_id=uploaded.id,
        tier="agentic",
        version="latest",
        expand=["markdown"],
        output_options={"markdown": {"tables": {"output_tables_as_markdown": True}}},
    )
    pages = result.markdown.pages if result.markdown else []
    if not pages or any(not page.success for page in pages):
        raise ValueError("LlamaParse no devolvió Markdown completo para todas las páginas.")
    markdown = "\n\n".join(page.markdown.strip() for page in pages if page.markdown)
    if not markdown:
        raise ValueError("LlamaParse devolvió un documento vacío.")
    return markdown + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdfs", nargs="+", type=Path, help="PDFs que querés convertir")
    parser.add_argument("--output-dir", type=Path, help="Carpeta de salida (por defecto, junto al PDF)")
    args = parser.parse_args()

    jobs = []
    for pdf in args.pdfs:
        if pdf.suffix.lower() != ".pdf" or not pdf.is_file():
            parser.error(f"No encontré un PDF válido en {pdf}")
        target = (args.output_dir or pdf.parent) / f"{pdf.stem}.md"
        if target.exists() or target.resolve() in [path.resolve() for _, path in jobs]:
            parser.error(f"El destino ya existe o está repetido: {target}")
        jobs.append((pdf, target))

    try:
        from dotenv import load_dotenv
        from llama_cloud import APIError, LlamaCloud
    except ImportError:
        parser.error("Instalá las dependencias de fetch-agent/requirements.txt.")

    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv("LLAMA_CLOUD_API_KEY", "").strip()
    if not api_key:
        parser.error("Agregá LLAMA_CLOUD_API_KEY a fetch-agent/.env.")

    failed = False
    with LlamaCloud(api_key=api_key, timeout=60.0) as client:
        for pdf, target in jobs:
            try:
                markdown = parse_pdf(client, pdf)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("x", encoding="utf-8") as output:
                    output.write(markdown)
                print(f"{pdf.name} -> {target}")
            except APIError as exc:
                status = getattr(exc, "status_code", None)
                detail = f"HTTP {status}" if status is not None else type(exc).__name__
                print(f"{pdf.name}: LlamaParse falló ({detail}).", file=sys.stderr)
                failed = True
            except (OSError, ValueError) as exc:
                print(f"{pdf.name}: {exc}", file=sys.stderr)
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
