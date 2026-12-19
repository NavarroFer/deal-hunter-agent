from decimal import Decimal
from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import deal_hunter
import quotes
from pdf_to_markdown import parse_pdf
from web import make_server


class DemoComparisonTests(unittest.TestCase):
    def test_guided_preference_survives_until_quote_collection_and_reranks_samples(self):
        deal_hunter.reset()
        self.addCleanup(deal_hunter.reset)
        with make_server(0) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)

            def post(path, **body):
                connection.request("POST", path, json.dumps(body), {
                    "Content-Type": "application/json", "Cookie": "dh_session=" + "P" * 22,
                })
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                return json.loads(response.read())

            try:
                first = post("/message", text="hola", preference=None)
                self.assertEqual(first["intake"]["step"], "need")
                second = post("/message", text="200 resmas A4", preference="price")
                self.assertEqual(second["intake"]["step"], "source")
                original = post("/message", text="armame tres de prueba")["data"]
                self.assertTrue(original["sample"])
                self.assertEqual(original["winner"], "Distribuidora Norte")
                changed = post("/api-comparison", action="rerank", preference="balanced",
                               comparison_id=original["comparison_id"])["data"]
                self.assertTrue(changed["sample"])
                self.assertEqual(changed["winner"], "OfiMax")
                reminder = post("/message", text="hola")["data"]
                self.assertEqual(reminder["comparison_revision"], changed["comparison_revision"])
                stale = post("/message", text="cancelar", comparison_revision=original["comparison_revision"])
                self.assertEqual(stale["status"], "comparison_unavailable")
                valid = post("/message", text="cancelar", comparison_revision=changed["comparison_revision"])
                self.assertEqual(valid["status"], "cancelled")
            finally:
                connection.close()
                server.shutdown()
                worker.join(timeout=3)

    def test_demo_ranks_sample_quotes_without_reading_documents(self):
        with make_server(0) as server, patch("deal_hunter.run") as run:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/demo-comparison"
                with urlopen(url, timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    result = json.load(response)
                with urlopen(url + "?" + urlencode({"preference": '"price"'}), timeout=3) as response:
                    cheaper = json.load(response)["data"]
                with self.assertRaises(HTTPError) as invalid:
                    urlopen(url + "?" + urlencode({"preference": '{"precio": 200}'}), timeout=3)
                self.assertEqual(invalid.exception.code, 400)
            finally:
                server.shutdown()
                worker.join(timeout=3)
        run.assert_not_called()
        self.assertEqual(result["status"], "demo")
        data = result["data"]
        self.assertEqual(data["winner"], "OfiMax")
        self.assertEqual(cheaper["winner"], "Distribuidora Norte")
        self.assertEqual(data["rows"][0]["total"] - cheaper["rows"][0]["total"], 83330)
        self.assertEqual(cheaper["rows"][0]["score"], 100)
        self.assertEqual(cheaper["unit_prices"], data["unit_prices"])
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

    def test_rerank_keeps_order_in_sync_and_rejects_stale_confirmation(self):
        self.addCleanup(deal_hunter.reset)
        deal_hunter.reset()
        options = [
            quotes.Quote("Rápido", total=120, currency="ARS", iva_included=True, delivery_days=1, payment="30 días"),
            quotes.Quote("Económico", total=100, currency="ARS", iva_included=True, delivery_days=10, payment="contado"),
        ]
        first = deal_hunter._rank_comparison("buyer", "", "Compras", options, "test", [], 0, keep_comparison=True)
        self.assertEqual(first["data"]["winner"], "Rápido")
        comparison_id = first["data"]["comparison_id"]
        old_revision = first["data"]["comparison_revision"]
        preferences = quotes.priority_weights("price")
        self.assertEqual(deal_hunter.rerank("another-buyer", comparison_id, preferences)["status"], "comparison_unavailable")
        second = deal_hunter.rerank("buyer", comparison_id, preferences)
        self.assertEqual(second["data"]["winner"], "Económico")
        self.assertEqual(deal_hunter._pending["buyer"]["quote"].supplier, "Económico")
        retried = deal_hunter.rerank("buyer", comparison_id, preferences)
        self.assertEqual(retried["data"]["comparison_revision"], second["data"]["comparison_revision"])
        stale = deal_hunter.run("confirmo", sender="buyer", comparison_revision=old_revision)
        self.assertEqual(stale["status"], "comparison_unavailable")
        self.assertIn("buyer", deal_hunter._pending)
        current = deal_hunter.run("cancelar", sender="buyer", comparison_revision=second["data"]["comparison_revision"])
        self.assertEqual(current["status"], "cancelled")

    def test_prompt_priority_keeps_invalid_quotes_out_of_first_place(self):
        options = [
            quotes.Quote("Barato", total=100, currency="ARS", iva_included=True, delivery_days=7),
            quotes.Quote("Rápido", total=110, currency="ARS", iva_included=True, delivery_days=1),
            quotes.Quote("Vencido", total=10, currency="ARS", iva_included=True, delivery_days=1,
                         valid_until=deal_hunter.date(2025, 12, 12)),
        ]
        request = "No tengo apuro, priorizá el precio. " + " || ".join(f"Proveedor: {quote.supplier}" for quote in options)
        with patch("deal_hunter._extract", return_value=(options, "reglas locales", "")):
            result = deal_hunter.run(request, sender="chat-priority")
        self.addCleanup(deal_hunter.reset)
        data = result["data"]
        self.assertEqual(data["winner"], "Barato")
        self.assertEqual(data["weights"], quotes.PRIORITIES["price"])
        self.assertFalse(data["rows"][-1]["eligible"])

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
