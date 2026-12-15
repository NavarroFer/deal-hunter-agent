"""Convert PDFs to Markdown with LlamaParse before submitting quotes for comparison."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


def parse_pdf(
    client, pdf: Path | tuple[str, bytes, str], *, poll_timeout: float = 300.0,
) -> str:
    uploaded = client.files.create(file=str(pdf) if isinstance(pdf, Path) else pdf, purpose="parse")
    result = client.parsing.parse(
        file_id=uploaded.id,
        tier="agentic",
        version="latest",
        expand=["markdown"],
        timeout=poll_timeout,
        output_options={"markdown": {"tables": {"output_tables_as_markdown": True}}},
    )
    pages = result.markdown.pages if result.markdown else []
    if not pages or any(not page.success for page in pages):
        raise ValueError("LlamaParse no devolvió Markdown completo para todas las páginas.")
    markdown = "\n\n".join(page.markdown.strip() for page in pages if page.markdown)
    if not markdown:
        raise ValueError("LlamaParse devolvió un documento vacío.")
    return markdown + "\n"


def parse_uploaded_document(filename: str, data: bytes, mime: str, *, poll_timeout: float = 100.0) -> str:
    """Convert a PDF or image to Markdown, including text recovered by OCR."""
    api_key = os.getenv("LLAMA_CLOUD_API_KEY", "").strip()
    if not api_key:
        raise ValueError("Falta configurar LLAMA_CLOUD_API_KEY para leer el archivo con OCR.")
    try:
        from llama_cloud import LlamaCloud
    except ImportError as exc:
        raise ValueError("Instalá llama-cloud desde fetch-agent/requirements.txt.") from exc

    suffix = ".png" if mime == "image/png" else ".pdf"
    name = Path(filename).name
    if not name.lower().endswith(suffix):
        name += suffix
    try:
        with LlamaCloud(api_key=api_key, timeout=35.0, max_retries=0) as client:
            return parse_pdf(client, (name, data, mime), poll_timeout=poll_timeout)
    except ValueError:
        raise
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        detail = f"HTTP {status}" if status is not None else type(exc).__name__
        kind = "PDF" if mime == "application/pdf" else "PNG"
        raise ValueError(f"No pude convertir el {kind} con LlamaParse ({detail}).") from exc


def parse_uploaded_pdf(filename: str, data: bytes) -> str:
    return parse_uploaded_document(filename, data, "application/pdf", poll_timeout=180.0)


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
