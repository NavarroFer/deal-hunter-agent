import base64
from datetime import date
import io
import json
import os
from pathlib import Path
import sys
from threading import Thread
from types import SimpleNamespace
import unittest
from urllib.error import HTTPError
from unittest.mock import Mock, patch
from http.client import HTTPConnection

import deal_hunter
import llm_client
import quote_sources
from pdf_to_markdown import parse_uploaded_pdf
from web import make_server


_DOCS = Path(__file__).resolve().parent.parent / "docs"
_FILES = [
    "presupuesto-papelera-sur.csv",
    "presupuesto-ofimax.csv",
    "presupuesto-distribuidora-norte.csv",
    "presupuesto-insumos-atlantico.pdf",
    "presupuesto-oficina-del-puerto.pdf",
]


class LiveComparisonTests(unittest.TestCase):
    def test_http_flow_routes_only_pdf_to_llamaparse_and_compares_all_items(self):
        demo = json.loads((Path(__file__).parent / "examples" / "comparacion-demo.json").read_text(encoding="utf-8"))["data"]
        matrix = demo["unit_prices"]
        terms = {row["supplier"]: row for row in demo["rows"]}
        model_quotes = [
            {
                "supplier": supplier["name"], "currency": "ARS", "total": None,
                "iva_included": supplier["iva_included"], "iva_rate": 21,
                "delivery_days": terms[supplier["name"]]["delivery_days"],
                "payment_terms": terms[supplier["name"]]["payment"],
                "valid_until": "2027-01-31",
                "items": [
                    {"description": item["description"], "comparison_label": item["description"],
                     "quantity": item["quantity"], "unit_price": item["offers"][index]["quoted"]}
                    for item in matrix["items"]
                ],
            }
            for index, supplier in enumerate(matrix["suppliers"])
        ]

        def markdown(name, data):
            self.assertTrue(data.startswith(b"%PDF"))
            return (_DOCS / "markdown" / Path(name).with_suffix(".md")).read_text(encoding="utf-8")

        files = [
            {"name": name, "mime": "application/pdf" if name.endswith(".pdf") else "text/csv",
             "data": base64.b64encode((_DOCS / name).read_bytes()).decode("ascii")}
            for name in _FILES
        ]
        reply = {"text": json.dumps({"quotes": model_quotes}), "model": "modelo-de-prueba"}
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "test-openai-key"}, clear=True),
            patch("deal_hunter.parse_uploaded_pdf", side_effect=markdown) as parse,
            patch("deal_hunter.complete_sync", return_value=reply) as complete,
            patch("deal_hunter._fetch_rate", return_value=1000) as fx,
            patch("deal_hunter.date") as clock,
            patch("deal_hunter._confirm") as confirm,
            make_server(0) as server,
        ):
            clock.today.return_value = date(2026, 12, 12)
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                connection.request(
                    "POST", "/api-comparison",
                    body=json.dumps({"text": "Compará las cotizaciones.", "files": files,
                                     "comparison_currency": "USD"}).encode(),
                    headers={"Content-Type": "application/json"},
                )
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                result = json.loads(response.read())
            finally:
                connection.close()
                server.shutdown()
                worker.join(timeout=3)

        self.assertCountEqual([call.args[0] for call in parse.call_args_list], _FILES[-2:])
        confirm.assert_not_called()
        prompt = complete.call_args.args[0]
        self.assertIn("Documento 1: presupuesto-papelera-sur.csv", prompt)
        self.assertIn("Precio unitario sin IVA", prompt)
        self.assertIn("| Artículo | Cant. | Unitario | Importe |", prompt)
        self.assertNotIn("%PDF", prompt)
        self.assertTrue(complete.call_args.kwargs["openai_only"])
        self.assertTrue(complete.call_args.kwargs["json_output"])
        self.assertEqual(result["status"], "awaiting_confirmation")
        data = result["data"]
        self.assertEqual(data["method"], "OpenAI · modelo-de-prueba")
        self.assertEqual(data["currency"], "USD")
        fx.assert_called_once()
        self.assertEqual(fx.call_args.args[:2], ("USD", "ARS"))
        self.assertEqual(data["winner"], "OfiMax")
        self.assertAlmostEqual(data["rows"][0]["total"], terms["OfiMax"]["total"] / 1000)
        self.assertEqual(deal_hunter._pending["web-local"]["currency"], "ARS")
        self.assertEqual(len(data["rows"]), 5)
        self.assertEqual(len(data["unit_prices"]["items"]), 10)
        resma = data["unit_prices"]["items"][0]
        offers = {supplier["name"]: offer
                  for supplier, offer in zip(data["unit_prices"]["suppliers"], resma["offers"])}
        self.assertEqual(offers["Papelera Sur"]["quoted"], 4500)
        self.assertEqual(offers["Papelera Sur"]["currency"], "ARS")
        self.assertEqual(offers["Papelera Sur"]["with_iva"], 5.45)
        self.assertEqual(offers["OfiMax"]["with_iva"], 5.2)

    def test_manual_rate_in_both_directions_without_calling_provider(self):
        for source, target, expected in (("USD", "ARS", 1500), ("ARS", "USD", 1 / 1500)):
            with self.subTest(target=target), patch("deal_hunter._fetch_rate") as fx:
                rates, notes = deal_hunter._fx_rates("dólar: 1500", {source}, target, 1)
                self.assertEqual(rates[source], expected)
                self.assertIn("cotización que indicaste", notes[0])
                fx.assert_not_called()

    def test_the_documents_decide_the_vat_basis_over_the_model(self):
        """The published model answered iva_included=true for all five samples."""
        demo = json.loads((Path(__file__).parent / "examples" / "comparacion-demo.json").read_text(encoding="utf-8"))["data"]
        matrix = demo["unit_prices"]
        terms = {row["supplier"]: row for row in demo["rows"]}
        model_quotes = [
            {
                "supplier": supplier["name"], "currency": "ARS", "iva_included": True, "iva_rate": 21,
                "delivery_days": terms[supplier["name"]]["delivery_days"],
                "payment_terms": terms[supplier["name"]]["payment"],
                # It also took the grand total with VAT from the quote with net prices.
                "total": "2.092.416,70" if supplier["name"] == "Insumos Atlántico" else None,
                "items": [
                    {"description": item["description"], "quantity": item["quantity"],
                     "unit_price": item["offers"][index]["quoted"]}
                    for item in matrix["items"]
                ],
            }
            for index, supplier in enumerate(matrix["suppliers"])
        ]
        files = [(name, "text/csv", (_DOCS / name).read_bytes()) for name in _FILES[:3]]
        files += [(name, "application/pdf", (_DOCS / name).read_bytes()) for name in _FILES[3:]]
        reply = {"text": json.dumps({"quotes": model_quotes}), "model": "modelo-de-prueba"}
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "test-openai-key"}, clear=True),
            patch("deal_hunter.parse_uploaded_pdf", side_effect=lambda name, data: (
                _DOCS / "markdown" / Path(name).with_suffix(".md")).read_text(encoding="utf-8")),
            patch("deal_hunter.complete_sync", return_value=reply),
        ):
            result = deal_hunter.run_live("", sender="test-live-vat", attachments=files)

        data = result["data"]
        included = {s["name"]: s["iva_included"] for s in data["unit_prices"]["suppliers"]}
        self.assertEqual(included, {s["name"]: s["iva_included"] for s in matrix["suppliers"]})
        totals = {row["supplier"]: round(row["total"], 2) for row in data["rows"]}
        self.assertEqual(totals, {row["supplier"]: round(row["total"], 2) for row in demo["rows"]})
        self.assertEqual(data["winner"], "OfiMax")
        self.assertFalse([p for row in data["rows"] for p in row["problems"] if "no coincide" in p])

    def test_web_handler_preserves_the_proxy_session_in_both_modes(self):
        tests = [
            ("/message", "A" * 22),
            ("/api-comparison", "B" * 22),
            ("/message", "C" * 10),
        ]
        result = {"text": "prueba", "status": "needs_input"}
        with (
            patch("web.deal_hunter.run", return_value=result) as standard,
            patch("web.deal_hunter.run_live", return_value=result) as live,
            make_server(0) as server,
        ):
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                for path, token in tests:
                    connection.request(
                        "POST", path, body=b'{"text":"comparar"}',
                        headers={"Content-Type": "application/json", "Cookie": "dh_session=" + token},
                    )
                    response = connection.getresponse()
                    self.assertEqual(response.status, 200)
                    response.read()
                for invalid in ("EUR", ["USD"], "https://example.com"):
                    connection.request(
                        "POST", "/api-comparison",
                        body=json.dumps({"text": "comparar", "comparison_currency": invalid}),
                        headers={"Content-Type": "application/json"},
                    )
                    response = connection.getresponse()
                    self.assertEqual(response.status, 400)
                    response.read()
            finally:
                connection.close()
                server.shutdown()
                worker.join(timeout=3)

        self.assertEqual([call.kwargs["sender"] for call in standard.call_args_list],
                         ["web-" + "A" * 22, "web-local"])
        live.assert_called_once_with("comparar", sender="web-" + "B" * 22, attachments=[], comparison_currency=None)

    def test_live_reader_sends_png_and_legacy_excel_through_document_to_text(self):
        png = b"\x89PNG\r\n\x1a\n" + b"quote"
        xls = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"sheet"
        with patch("deal_hunter.quote_sources.document_to_text", side_effect=["png-text", "xls-text"]) as reader:
            self.assertEqual(deal_hunter._live_document("foto.png", "image/png", png), ("png-text", False))
            self.assertEqual(deal_hunter._live_document("lista.xls", "application/vnd.ms-excel", xls), ("xls-text", False))
        self.assertEqual(reader.call_count, 2)

    def test_browser_xlsx_text_is_not_treated_as_a_workbook(self):
        text = b"Proveedor: OfiMax\nItem: Resma A4 | 200 | 5200"
        self.assertFalse(quote_sources.is_excel("lista.xlsx", "text/plain", text))
        content, was_pdf = deal_hunter._live_document("lista.xlsx", "text/plain", text)
        self.assertFalse(was_pdf)
        self.assertIn("OfiMax", content)

    def test_llamaparse_failure_does_not_submit_an_incomplete_comparison(self):
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "test-openai-key"}, clear=True),
            patch("deal_hunter.parse_uploaded_pdf", side_effect=ValueError("PDF ilegible.")),
            patch("deal_hunter.complete_sync") as complete,
        ):
            result = deal_hunter.run_live(
                "", sender="test-live-failure",
                attachments=[("presupuesto.txt", "text/plain", b"%PDF-1.4"), ("otro.csv", "text/csv", b"otro")],
            )
        self.assertEqual(result["status"], "api_error")
        self.assertIn("PDF ilegible", result["text"])
        complete.assert_not_called()

    def test_pdf_skill_uploads_the_attachment_as_a_pdf_and_returns_markdown(self):
        client = Mock()
        client.files.create.return_value.id = "uploaded"
        client.parsing.parse.return_value.markdown.pages = [
            SimpleNamespace(success=True, markdown="# Proveedor"),
        ]
        sdk = SimpleNamespace(LlamaCloud=Mock())
        manager = sdk.LlamaCloud.return_value
        manager.__enter__ = Mock(return_value=client)
        manager.__exit__ = Mock(return_value=False)
        with (
            patch.dict(os.environ, {"LLAMA_CLOUD_API_KEY": "test-llama-key"}, clear=True),
            patch.dict(sys.modules, {"llama_cloud": sdk}),
        ):
            self.assertEqual(parse_uploaded_pdf("cotizacion.txt", b"%PDF-"), "# Proveedor\n")
        client.files.create.assert_called_once_with(
            file=("cotizacion.txt.pdf", b"%PDF-", "application/pdf"), purpose="parse",
        )

    def test_openai_401_explains_the_key_problem_without_exposing_the_provider_body(self):
        secret = "test-secret-for-openai"
        error = HTTPError(
            "https://api.openai.com/v1/chat/completions", 401, "Unauthorized", {},
            io.BytesIO(f"Incorrect API key: {secret}".encode()),
        )
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": secret}, clear=True),
            patch("llm_client.urllib.request.urlopen", side_effect=error),
        ):
            with self.assertRaisesRegex(RuntimeError, "autenticación .*OPENAI_API_KEY") as caught:
                llm_client.complete_sync("Cotizaciones", openai_only=True, json_output=True)
        self.assertNotIn(secret, str(caught.exception))
        self.assertIn("dos CSV", str(caught.exception))

    def test_openai_client_uses_json_mode_without_selecting_nebius(self):
        response = {"model": "modelo-de-prueba", "choices": [{"message": {"content": '{"quotes":[]}'}}]}
        with (
            patch.dict(os.environ, {
                "NEBIUS_API_KEY": "test-nebius-key",
                "OPENAI_API_KEY": "test-openai-key",
                "OPENAI_BASE_URL": "https://example.invalid/v1",
            }, clear=True),
            patch("llm_client.urllib.request.urlopen",
                  return_value=io.BytesIO(json.dumps(response).encode())) as urlopen,
        ):
            result = llm_client.complete_sync("Cotizaciones", openai_only=True, json_output=True)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-openai-key")
        body = json.loads(request.data)
        self.assertEqual(body["response_format"], {"type": "json_object"})
        self.assertIs(body["store"], False)
        self.assertEqual(result["provider"], "openai")


if __name__ == "__main__":
    unittest.main()
