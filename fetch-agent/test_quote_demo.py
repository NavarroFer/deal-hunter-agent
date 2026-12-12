from decimal import Decimal
import json
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.request import urlopen

import deal_hunter
from pdf_to_markdown import parse_pdf
from web import make_server


class DemoComparisonTests(unittest.TestCase):
    def test_demo_serves_frozen_ranking_without_running_comparison(self):
        with make_server(0) as server, patch("deal_hunter.run") as run:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/demo-comparison"
                with urlopen(url, timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    result = json.load(response)
            finally:
                server.shutdown()
                worker.join(timeout=3)
        run.assert_not_called()
        self.assertEqual(result["status"], "demo")
        data = result["data"]
        self.assertEqual(data["winner"], "OfiMax")
        self.assertEqual(len(data["rows"]), 5)
        suppliers = data["unit_prices"]["suppliers"]
        items = data["unit_prices"]["items"]
        self.assertEqual(len(suppliers), 5)
        self.assertEqual(len(items), 10)
        self.assertTrue(all(len(item["offers"]) == 5 for item in items))
        totals = {row["supplier"]: Decimal(str(row["total"])) for row in data["rows"]}
        for index, supplier in enumerate(suppliers):
            values = [item["offers"][index] for item in items]
            rate = Decimal("1") if supplier["iva_included"] else Decimal("1.21")
            for offer in values:
                self.assertEqual(Decimal(str(offer["with_iva"])), offer["quoted"] * rate)
            self.assertEqual(
                sum(Decimal(str(offer["with_iva"])) * item["quantity"]
                    for offer, item in zip(values, items)),
                totals[supplier["name"]],
            )
        self.assertEqual(items[0]["offers"][0], {"quoted": 4500, "with_iva": 5445})
        self.assertEqual(items[0]["offers"][1], {"quoted": 5200, "with_iva": 5200})

    def test_markdown_sections_stay_with_their_attachment(self):
        markdown = "\n\n---\n\n".join(f"Sección {i}" for i in range(6))
        attachments = [
            ("proveedor-1.md", "text/markdown", markdown.encode()),
            ("proveedor-2.md", "application/markdown", b"Otra oferta"),
        ]
        with patch("deal_hunter._extract", return_value=([], "reglas locales", "")) as extract:
            deal_hunter.run("Compará las cotizaciones.", sender="markdown-test", load_attachments=lambda: attachments)
        blocks, text, _ = extract.call_args.args
        self.assertEqual(blocks, [markdown, "Otra oferta"])
        self.assertIn(markdown, text)
        self.assertIn("Otra oferta", text)


class LlamaParseTests(unittest.TestCase):
    def test_parse_requests_markdown_tables_and_combines_pages(self):
        client = Mock()
        client.files.create.return_value.id = "file-id"
        client.parsing.parse.return_value.markdown.pages = [
            SimpleNamespace(success=True, markdown="# Proveedor"),
            SimpleNamespace(success=True, markdown="| Ítem | Precio |"),
        ]
        self.assertEqual(parse_pdf(client, Path("quote.pdf")), "# Proveedor\n\n| Ítem | Precio |\n")
        client.files.create.assert_called_once_with(file="quote.pdf", purpose="parse")
        self.assertEqual(client.parsing.parse.call_args.kwargs["file_id"], "file-id")
        self.assertEqual(client.parsing.parse.call_args.kwargs["expand"], ["markdown"])
        self.assertTrue(client.parsing.parse.call_args.kwargs["output_options"]["markdown"]
                        ["tables"]["output_tables_as_markdown"])

    def test_parse_rejects_an_incomplete_document(self):
        client = Mock()
        client.parsing.parse.return_value.markdown.pages = [
            SimpleNamespace(success=True, markdown="# Proveedor"),
            SimpleNamespace(success=False),
        ]
        with self.assertRaisesRegex(ValueError, "todas las páginas"):
            parse_pdf(client, Path("quote.pdf"))


if __name__ == "__main__":
    unittest.main()
