"""Automated unit + HTTP smoke tests for Deal Hunter Agent. No real keys, no outside network."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import threading
import time
import unittest
from contextlib import redirect_stdout
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from pypdf import PdfReader

import agent
import deal_hunter
import fetch_users_ping
import purchase_order
import quote_sources
import quotes

_HERE = Path(__file__).resolve().parent
NEED = "Necesito 200 resmas A4, comparame estas 3 cotizaciones"
QUOTES = [(_HERE / "examples" / f"presupuesto-{n}.txt").read_text() for n in (1, 2, 3)]
REQUEST = "\n\n".join([NEED, *QUOTES])
_BLANK = (
    "NEBIUS_API_KEY", "NEBIUS_MODEL_ID", "NEBIUS_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL",
    "RESEND_API_KEY", "PO_TEST_RECIPIENT", "PO_ALLOWED_RECIPIENTS", "PO_FROM_EMAIL",
    "PO_BUYER_NAME", "MS_PROJECT_ID", "MS_INGEST_KEY", "AGENT_SLA_SECONDS", "LLM_TIMEOUT_SECONDS",
    "AGENT_NAME", "NEXT_PUBLIC_FETCH_HANDLE",
)


class _MockServer:
    """Stands in for Resend, the model API, the FX API and Shipmas telemetry."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.gets: list[str] = []
        self.resend_status = 200
        self.model_content = ""
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:
                return

            def _reply(self, status: int, data: dict) -> None:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(data).encode("utf-8"))

            def do_GET(self) -> None:
                parent.gets.append(self.path)
                self._reply(200, {"rates": {"ARS": 1000}})

            def do_POST(self) -> None:
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8")
                body = json.loads(raw or "{}")
                parent.calls.append(
                    {"path": self.path, "headers": dict(self.headers), "body": body, "raw": raw}
                )
                if self.path == "/emails":
                    return self._reply(parent.resend_status, {"id": "email_123"})
                if self.path == "/v1/chat/completions":
                    return self._reply(200, {
                        "model": "test/model",
                        "choices": [{"message": {"content": parent.model_content}}],
                    })
                self._reply(200, {"ok": True})

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def paths(self, path: str) -> list[dict]:
        return [call for call in self.calls if call["path"] == path]

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        agent.reset_state()
        self.mock = _MockServer()
        self.addCleanup(self.mock.close)
        env = patch.dict(os.environ, {name: "" for name in _BLANK})
        env.start()
        self.addCleanup(env.stop)
        for target, value in (
            ("purchase_order.RESEND_URL", f"{self.mock.url}/emails"),
            ("deal_hunter.FX_URL", f"{self.mock.url}/fx/"),
        ):
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def ask(self, text: str, sender: str = "agent1qbuyer", **kwargs) -> str:
        kwargs.setdefault("track_usage", False)
        return asyncio.run(agent.handle_user_query(text, sender=sender, **kwargs))

    def allow_sending(self) -> None:
        os.environ["RESEND_API_KEY"] = "re_test_key"
        os.environ["PO_ALLOWED_RECIPIENTS"] = "@ofimax.example"


class CompareTests(_Base):
    def test_ranks_three_quotes_and_asks_for_confirmation(self) -> None:
        reply = self.ask(REQUEST)
        self.assertIn("### deal-hunter", reply)
        self.assertIn("**Ganador: OfiMax** (91.1/100)", reply)
        # 1.089.000 (Papelera Sur with 21% IVA added) - 1.040.000
        self.assertIn("**Ahorro frente al más caro:** ARS 49.000,00", reply)
        self.assertIn("ARS 1.089.000,00", reply)
        self.assertIn("Distribuidora Norte: falta validez", reply)
        self.assertTrue(reply.endswith("¿Confirmo la orden de compra para OfiMax? Te la dejo en PDF."))
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_one_line_jury_prompt(self) -> None:
        self.assertNotIn("\n", deal_hunter.EXAMPLE)
        reply = self.ask(deal_hunter.EXAMPLE)
        self.assertIn("**Ganador: OfiMax**", reply)

    def test_markdown_table(self) -> None:
        table = (
            "Necesito 10 sillas\n"
            "| Proveedor | Total | IVA | Entrega | Pago | Email |\n"
            "|---|---|---|---|---|---|\n"
            "| Alfa | $100.000 | incluido | 5 días | contado | a@alfa.example |\n"
            "| Beta | $90.000 | incluido | 5 días | contado | b@beta.example |\n"
        )
        self.assertIn("**Ganador: Beta**", self.ask(table))

    def test_converts_currency_with_stated_rate_or_fx_api(self) -> None:
        pair = (
            "Proveedor: Local; Total: $900.000; IVA: incluido; Entrega: 3 días; Pago: contado; "
            "Email: a@l.example || Proveedor: Import; Total: USD 500; IVA: incluido; "
            "Entrega: 3 días; Pago: contado; Email: b@i.example"
        )
        stated = self.ask(f"Necesito 1 notebook, dólar: 1500. {pair}")
        self.assertIn("ARS 750.000,00", stated)
        fetched = self.ask(f"Necesito 1 notebook. {pair}")
        self.assertIn("ARS 500.000,00", fetched)
        self.assertIn("open.er-api.com", fetched)

    def test_fx_rates_are_fetched_together_and_reused(self) -> None:
        def quote(supplier: str, total: str, email: str) -> str:
            return (
                f"Proveedor: {supplier}; Total: {total}; IVA: incluido; Entrega: 3 días; "
                f"Pago: contado; Email: {email}"
            )
        text = "Necesito 1 notebook. " + " || ".join([
            quote("Local A", "$900.000", "a@a.example"),
            quote("Local B", "$800.000", "b@b.example"),
            quote("Import USD", "USD 500", "c@c.example"),
            quote("Import EUR", "EUR 400", "d@d.example"),
        ])
        first = self.ask(text)
        self.assertIn("open.er-api.com", first)
        self.assertIn("ARS 500.000,00", first)
        self.assertIn("ARS 400.000,00", first)
        self.assertEqual(sorted(path for path in self.mock.gets if path.startswith("/fx/")), ["/fx/EUR", "/fx/USD"])
        self.ask(text)
        self.assertEqual(sorted(path for path in self.mock.gets if path.startswith("/fx/")), ["/fx/EUR", "/fx/USD"])

    def test_expired_and_short_quotes_cannot_win(self) -> None:
        reply = self.ask(
            "Necesito 100 cajas. Proveedor: Vieja; Total: $10; Validez: 01/01/2020; Entrega: 1 día; "
            "Pago: contado; Email: a@v.example || Proveedor: Corta; Ítem: caja | 10 | $1; "
            "Entrega: 1 día; Pago: contado; Email: b@c.example || Proveedor: Buena; Total: $5.000; "
            "Entrega: 9 días; Pago: contado; Email: c@b.example"
        )
        self.assertIn("**Ganador: Buena**", reply)
        self.assertIn("vencido", reply)
        self.assertIn("cotiza 10 unidades y pediste 100", reply)

    def test_one_quote_or_small_talk_gets_help(self) -> None:
        hello = self.ask("hola")
        self.assertIn("### deal-hunter", hello)
        self.assertIn("¿Qué necesitás comprar?", hello)
        self.assertNotIn(deal_hunter.EXAMPLE, hello)
        one = self.ask(QUOTES[0], sender="agent1qone")
        self.assertIn("Mandame el segundo", one)
        self.assertNotIn("Ganador:", one)
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_guided_chat_compares_after_the_second_quote(self) -> None:
        self.assertIn("¿Qué necesitás comprar?", self.ask("hola"))
        asked = self.ask(NEED)
        self.assertIn("Anoté:", asked)
        self.assertIn("armo tres de prueba", asked)
        self.assertIn("primer presupuesto", self.ask("tengo presupuestos"))
        first = self.ask(QUOTES[0])
        self.assertIn("Mandame el segundo", first)
        ranked = self.ask(QUOTES[1])
        self.assertIn("**Ganador: OfiMax**", ranked)
        self.assertTrue(ranked.endswith("¿Confirmo la orden de compra para OfiMax? Te la dejo en PDF."))
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_guided_chat_repeats_the_question_if_you_say_hello_again(self) -> None:
        self.ask("hola")
        self.ask("200 resmas A4")
        again = self.ask("hola")
        self.assertIn("armo tres de prueba", again)
        self.assertNotIn("No te entendí", again)

    def test_guided_chat_builds_sample_quotes_when_asked(self) -> None:
        self.ask("hola")
        self.ask("200 resmas A4")
        ranked = self.ask("armame tres de prueba")
        self.assertIn("**Ganador: OfiMax**", ranked)
        self.assertIn("presupuestos son de prueba", ranked)
        self.assertTrue(ranked.endswith("¿Confirmo la orden de compra para OfiMax? Te la dejo en PDF."))
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_guided_chat_does_not_block_the_one_line_example(self) -> None:
        self.ask("hola")
        reply = self.ask(deal_hunter.EXAMPLE)
        self.assertIn("**Ganador: OfiMax**", reply)

    def test_cancel_clears_the_guided_chat(self) -> None:
        self.ask("hola")
        self.assertIn("no comparé nada", self.ask("cancelar"))
        self.assertIn("¿Qué necesitás comprar?", self.ask("hola"))

    def test_guided_chat_collects_one_attachment_at_a_time(self) -> None:
        first = deal_hunter.run(
            NEED, sender="agent1qfiles",
            load_attachments=lambda: [("uno.txt", "text/plain", QUOTES[0].encode())],
        )
        self.assertIn("Mandame el segundo", first["text"])
        second = deal_hunter.run(
            "", sender="agent1qfiles",
            load_attachments=lambda: [("dos.txt", "text/plain", QUOTES[1].encode())],
        )
        self.assertIn("**Ganador: OfiMax**", second["text"])
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_follow_up_repeats_the_pending_winner(self) -> None:
        ranked = deal_hunter.run(REQUEST, sender="agent1qbuyer")
        self.assertEqual(ranked["data"]["winner"], "OfiMax")
        reminded = deal_hunter.run("hola", sender="agent1qbuyer")
        self.assertEqual(reminded["status"], "awaiting_confirmation")
        self.assertEqual(reminded["data"]["winner"], "OfiMax")
        self.ask(REQUEST)
        os.environ["NEBIUS_API_KEY"] = "test-nebius-key"
        os.environ["NEBIUS_MODEL_ID"] = "test/model"
        os.environ["NEBIUS_BASE_URL"] = f"{self.mock.url}/v1"
        self.mock.model_content = "no soy JSON"
        question = (
            "¿Por qué ganó OfiMax y no el más barato? "
            "Quiero entender el puntaje de entrega antes de confirmar la orden."
        )
        for text in ("¿por qué ganó?", "el mail está mal", question):
            reply = self.ask(text)
            self.assertIn("Sigue pendiente la orden para OfiMax (91.1/100).", reply)
            self.assertIn("confirmo", reply)
            self.assertIn("cancelar", reply)
            self.assertNotIn("2 a 5 presupuestos", reply)
        self.assertEqual(self.mock.paths("/v1/chat/completions"), [])
        reply = self.ask("confirmo")
        self.assertIn("OfiMax", reply)
        self.assertNotIn("No hay ninguna orden pendiente", reply)

    def test_new_quotes_replace_the_pending_order(self) -> None:
        self.ask(REQUEST)
        table = (
            "Necesito 10 sillas\n"
            "| Proveedor | Total | IVA | Entrega | Pago | Email |\n"
            "|---|---|---|---|---|---|\n"
            "| Alfa | $100.000 | incluido | 5 días | contado | a@alfa.example |\n"
            "| Beta | $90.000 | incluido | 5 días | contado | b@beta.example |\n"
        )
        self.assertIn("**Ganador: Beta**", self.ask(table))
        reply = self.ask("confirmo")
        self.assertIn("Beta", reply)
        self.assertNotIn("OfiMax", reply)

    def test_free_text_uses_the_model_and_rejects_invented_email(self) -> None:
        os.environ["NEBIUS_API_KEY"] = "test-nebius-key"
        os.environ["NEBIUS_MODEL_ID"] = "test/model"
        os.environ["NEBIUS_BASE_URL"] = f"{self.mock.url}/v1"
        row = {"total": 100, "currency": "ARS", "iva_included": True, "delivery_days": 2,
               "payment_terms": "contado"}
        self.mock.model_content = json.dumps({"quotes": [
            {**row, "supplier": "Uno", "email": "invented@evil.example"},
            {**row, "supplier": "Dos", "total": 200, "email": "dos@dos.example"},
        ]})
        reply = self.ask(
            "Presupuesto 1\nUno nos pasa cien pesos\nPresupuesto 2\nDos pide doscientos, dos@dos.example"
        )
        self.assertIn("lectura: test/model", reply)
        self.assertIn("**Ganador: Uno**", reply)
        self.assertIn("no trae email", reply)
        self.assertNotIn("invented@evil.example", reply)

    def test_bad_model_output_is_a_clear_error(self) -> None:
        os.environ["NEBIUS_API_KEY"] = "test-nebius-key"
        os.environ["NEBIUS_MODEL_ID"] = "test/model"
        os.environ["NEBIUS_BASE_URL"] = f"{self.mock.url}/v1"
        self.mock.model_content = "no soy JSON"
        reply = self.ask("Presupuesto 1\nalgo\nPresupuesto 2\notra cosa")
        self.assertIn("No pude leer al menos 2 presupuestos", reply)
        self.assertIn("respuesta que no puedo usar", reply)

    def test_skips_the_model_when_the_turn_has_no_time_left(self) -> None:
        os.environ["NEBIUS_API_KEY"] = "test-nebius-key"
        os.environ["NEBIUS_MODEL_ID"] = "test/model"
        os.environ["NEBIUS_BASE_URL"] = f"{self.mock.url}/v1"
        started = time.perf_counter()
        result = deal_hunter.run(
            "Presupuesto 1\nUno nos pasa cien pesos\nPresupuesto 2\nDos pide doscientos",
            sender="agent1qbuyer",
            budget_seconds=0.05,
        )
        self.assertLess(time.perf_counter() - started, 0.8)
        self.assertEqual(self.mock.paths("/v1/chat/completions"), [])
        self.assertEqual(result["status"], "needs_input")
        self.assertIn("no queda tiempo para consultar el modelo", result["text"])

    def test_text_attachments_are_read(self) -> None:
        files = [(f"#{n}", "text/plain", text.encode()) for n, text in enumerate(QUOTES, start=1)]
        reply = self.ask(NEED, load_attachments=lambda: files)
        self.assertIn("**Ganador: OfiMax**", reply)

    def test_links_must_be_public_https(self) -> None:
        for url in ("http://example.com/a", "https://127.0.0.1/a", "https://localhost/a",
                    "file:///etc/passwd", "https://example.com:8443/a"):
            with self.subTest(url), self.assertRaises(ValueError):
                quote_sources.fetch_link(url, timeout=1)


class ModelAmountTests(unittest.TestCase):
    SOURCE = "Precio unitario;Unidades;Vendido por\n$5.200,00;200;OfiMax"

    def total(self, unit_price: str, total: str = "null", source: str = SOURCE) -> float | None:
        reply = ('{"quotes":[{"supplier":"OfiMax","total":%s,'
                 '"items":[{"quantity":"200","unit_price":%s}]}]}' % (total, unit_price))
        quote = quotes.quotes_from_model(reply, source)[0]
        quotes.fill_totals(quote, 200)
        return quote.total

    def test_thousands_separator_survives_however_the_model_writes_it(self) -> None:
        for written in ('"$5.200,00"', "5200", "5.200", "5.2"):
            self.assertEqual(self.total(written), 1_040_000, written)

    def test_a_unit_price_repeated_as_the_total_is_replaced(self) -> None:
        self.assertEqual(self.total("5200", total="5200"), 1_040_000)

    def test_a_total_the_quote_never_states_is_added_up_by_the_code(self) -> None:
        self.assertEqual(self.total("5200", total="1040"), 1_040_000)

    def test_a_stated_total_is_kept(self) -> None:
        source = self.SOURCE + "\nTotal con descuento: $1.000.000"
        self.assertEqual(self.total("5200", total='"$1.000.000"', source=source), 1_000_000)

    def test_an_amount_missing_from_the_quote_is_flagged(self) -> None:
        reply = '{"quotes":[{"supplier":"OfiMax","items":[{"quantity":"200","unit_price":"4999"}]}]}'
        warnings = quotes.quotes_from_model(reply, self.SOURCE)[0].warnings
        self.assertIn("un monto no figura tal cual en el presupuesto; verificalo", warnings)


class SendTests(_Base):
    def test_confirm_sends_the_order_once_and_returns_the_id(self) -> None:
        self.allow_sending()
        self.ask(REQUEST)
        reply = self.ask("sí, confirmo")
        self.assertIn("### deal-hunter", reply)
        self.assertIn("ID de envío de Resend: `email_123`", reply)
        self.assertIn("Te adjunto el PDF", reply)
        (call,) = self.mock.paths("/emails")
        self.assertEqual(call["headers"]["Authorization"], "Bearer re_test_key")
        self.assertTrue(call["headers"]["Idempotency-Key"].startswith(f"OC-{date.today():%Y%m%d}-"))
        self.assertEqual(call["body"]["to"], ["ventas@ofimax.example"])
        html_page = call["body"]["html"]
        attachment = call["body"]["attachments"][0]
        self.assertTrue(attachment["filename"].endswith(".pdf"))
        self.assertEqual(attachment["content_type"], "application/pdf")
        pdf = base64.b64decode(attachment["content"])
        self.assertTrue(pdf.startswith(b"%PDF"))
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages)
        self.assertIn("#ff5a1f", html_page)
        self.assertIn("Deal Hunter", html_page)
        self.assertNotIn("<script>", html_page)
        for expected in ("OfiMax", "Resma A4 75g", "ARS 1.040.000,00", "Comprador no informado", "Deal Hunter"):
            self.assertIn(expected, html_page)
            self.assertIn(expected, text)
        self.assertIn("ya se envió", self.ask("confirmo"))
        self.assertEqual(len(self.mock.paths("/emails")), 1)

    def test_test_recipient_redirects_and_is_masked(self) -> None:
        os.environ["RESEND_API_KEY"] = "re_test_key"
        os.environ["PO_TEST_RECIPIENT"] = "owner@inbox.example"
        card = self.ask(REQUEST)
        self.assertIn("o***@inbox.example", card)
        self.assertNotIn("owner@", card + self.ask("confirmo"))
        self.assertEqual(self.mock.paths("/emails")[0]["body"]["to"], ["owner@inbox.example"])

    def test_unauthorized_recipient_gets_the_pdf_and_no_mail(self) -> None:
        os.environ["RESEND_API_KEY"] = "re_test_key"
        self.assertIn("no está autorizado", self.ask(REQUEST))
        result = deal_hunter.run("confirmo", sender="agent1qbuyer")
        self.assertEqual(result["status"], "delivered")
        self.assertIn("Te adjunto el PDF", result["text"])
        self.assertTrue(result["pdf_name"].endswith(".pdf"))
        self.assertTrue(base64.b64decode(result["pdf"]).startswith(b"%PDF"))
        self.assertIn("ya se entregó", deal_hunter.run("confirmo", sender="agent1qbuyer")["text"])
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_no_confirmation_without_the_exact_words(self) -> None:
        self.allow_sending()
        self.ask(REQUEST)
        self.ask("no confirmo nada todavía, tengo dudas")
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_cancel_and_other_senders_cannot_send(self) -> None:
        self.allow_sending()
        self.ask(REQUEST)
        self.assertIn("No hay ninguna orden pendiente", self.ask("confirmo", sender="agent1qother"))
        self.assertIn("Cancelada", self.ask("cancelar"))
        self.assertIn("No hay ninguna orden pendiente", self.ask("confirmo"))
        self.assertEqual(self.mock.paths("/emails"), [])

    def test_missing_key_and_resend_error_are_clear_and_retryable(self) -> None:
        os.environ["PO_ALLOWED_RECIPIENTS"] = "ventas@ofimax.example"
        self.ask(REQUEST)
        self.assertIn("falta RESEND_API_KEY", self.ask("confirmo"))
        os.environ["RESEND_API_KEY"] = "re_test_key"
        self.mock.resend_status = 403
        self.assertIn("Resend respondió HTTP 403", self.ask("confirmo"))
        self.mock.resend_status = 200
        self.assertIn("email_123", self.ask("confirmo"))
        keys = {call["headers"]["Idempotency-Key"] for call in self.mock.paths("/emails")}
        self.assertEqual(len(keys), 1)

    def test_outcome_log_records_status_without_private_data(self) -> None:
        self.allow_sending()
        sender = "agent1qbuyer"
        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            self.ask(REQUEST, sender=sender)
        self.assertIn("Request finished status=awaiting_confirmation", "\n".join(logs.output))

        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            reply = self.ask("confirmo", sender=sender)
        sent = "\n".join(logs.output)
        self.assertIn("Request finished status=sent", sent)
        self.assertIn("email_123", reply)
        for private in ("re_test_key", "ventas@ofimax.example", sender, "email_123"):
            self.assertNotIn(private, sent)

        self.ask(REQUEST, sender=sender)
        self.mock.resend_status = 403
        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            failed = self.ask("confirmo", sender=sender)
        http_failed = "\n".join(logs.output)
        self.assertIn("HTTP 403", failed)
        self.assertIn("Request finished status=send_failed http=403", http_failed)
        self.assertNotIn("onboarding@resend.dev", http_failed)
        self.mock.resend_status = 200

        with patch("urllib.request.urlopen", side_effect=TimeoutError("owner@inbox.example re_test_key")), \
                self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            retried = self.ask("confirmo", sender=sender)
        timed_out = "\n".join(logs.output)
        self.assertIn("TimeoutError", retried)
        self.assertIn("Request finished status=send_failed error=TimeoutError", timed_out)
        self.assertNotIn("owner@inbox.example", timed_out)
        self.assertNotIn("re_test_key", timed_out)

        other = "agent1qother"
        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            missing = self.ask("confirmo", sender=other)
        self.assertIn("No hay ninguna orden pendiente", missing)
        self.assertIn("Request finished status=nothing_pending", "\n".join(logs.output))
        self.assertNotIn(other, "\n".join(logs.output))

    def test_send_limit_per_sender(self) -> None:
        self.allow_sending()
        for _ in range(3):
            self.ask(REQUEST)
            self.assertIn("email_123", self.ask("confirmo"))
        self.ask(REQUEST)
        self.assertIn("límite de envíos", self.ask("confirmo"))
        self.assertEqual(len(self.mock.paths("/emails")), 3)

    def test_order_escapes_html_from_the_chat(self) -> None:
        quote = quotes.Quote(supplier="<script>x</script>", total=121, iva_included=True)
        page = purchase_order.render("OC-1", date.today(), "<b>", "cosas", quote, "ARS")
        self.assertNotIn("<script>", page)
        self.assertIn("ARS 100,00", page)


class AgentTests(_Base):
    def test_downloads_chat_pdf_and_csv_through_agentverse_storage(self) -> None:
        from uagents_core.contrib.protocols.chat import Resource, ResourceContent
        from uagents_core.identity import Identity

        docs = _HERE.parent / "docs"
        files = [
            ("application/pdf", (docs / "presupuesto-insumos-atlantico.pdf").read_bytes()),
            ("text/csv", (docs / "presupuesto-distribuidora-norte.csv").read_bytes()),
        ]
        asset_ids = [uuid4() for _ in files]
        messages = [ResourceContent(
            resource_id=uuid4(),
            resource=Resource(uri=f"agent-storage://https://agentverse.ai/v1/storage/{asset_id}", metadata={}),
        ) for asset_id in asset_ids]
        responses = {
            f"https://agentverse.ai/v1/storage/assets/{asset_id}/contents/":
                Mock(status_code=200, **{"json.return_value": {
                    "mime_type": mime, "contents": base64.b64encode(body).decode("ascii"),
                }})
            for asset_id, (mime, body) in zip(asset_ids, files)
        }
        with patch("uagents_core.storage.requests.get", side_effect=lambda **kw: responses[kw["url"]]) as download:
            loaded = agent._attachment_loader(Identity.generate(), messages)()

        self.assertEqual([(mime, body) for _, mime, body in loaded], files)
        self.assertEqual(download.call_count, 2)
        self.assertCountEqual([call.kwargs["url"] for call in download.call_args_list], responses)
        for call in download.call_args_list:
            self.assertTrue(call.kwargs["headers"]["Authorization"].startswith("Agent attr:"))

    def test_attachment_error_reports_http_status_without_private_body(self) -> None:
        from uagents_core.contrib.protocols.chat import Resource, ResourceContent
        from uagents_core.identity import Identity

        message = ResourceContent(resource_id=uuid4(), resource=Resource(uri="agent-storage://fixture", metadata={}))
        denied = Mock(status_code=403, text="private storage response")
        with patch("uagents_core.storage.requests.get", return_value=denied), self.assertLogs(agent.LOGGER) as logs:
            result = deal_hunter.run(
                "Compará", sender="fixture", load_attachments=agent._attachment_loader(Identity.generate(), [message]),
                chat_documents=True,
            )
        self.assertIn("HTTP 403", result["text"])
        self.assertIn("HTTP 403", "\n".join(logs.output))
        self.assertNotIn("private storage response", result["text"] + "\n".join(logs.output))

    def test_downloads_asi_attachment_from_resource_metadata(self) -> None:
        from uagents_core.contrib.protocols.chat import Resource, ResourceContent
        from uagents_core.identity import Identity

        path = "/fetch-ai/raw/upload/v123/chat-images/fixture.csv"
        message = ResourceContent(resource_id=uuid4(), resource=Resource(
            uri="agent-storage://fixture", metadata={
                "url": "https://res.cloudinary.com" + path, "filename": "proveedor.csv",
            },
        ))
        content = b"Producto,Precio\nCinta,900\n"
        response = Mock(status=200, headers={"Content-Type": "text/csv"})
        response.read1.side_effect = [content, b""]
        with (
            patch("quote_sources._PublicHTTPSConnection") as connect,
            patch("uagents_core.storage.ExternalStorage.download") as storage,
        ):
            connect.return_value.getresponse.return_value = response
            loaded = agent._attachment_loader(Identity.generate(), [message])()
        self.assertEqual(loaded, [("proveedor.csv", "text/csv", content)])
        connect.assert_called_once_with("res.cloudinary.com", timeout=10.0)
        connect.return_value.request.assert_called_once_with("GET", path)
        storage.assert_not_called()

    def test_asi_attachment_download_rejects_other_destinations_and_redirects(self) -> None:
        import quote_sources

        with patch("quote_sources._PublicHTTPSConnection") as connect:
            for url in (
                "https://res.cloudinary.com.evil.example/fetch-ai/raw/upload/file.csv",
                "https://res.cloudinary.com/other-account/raw/upload/file.csv",
                "https://res.cloudinary.com/fetch-ai/raw/upload/../fetch/file.csv",
            ):
                with self.assertRaises(quote_sources.QuoteDownloadError):
                    quote_sources.download_asi_attachment(url)
            connect.assert_not_called()

            response = Mock(status=302, headers={"Location": "https://other.example/file.csv"})
            connect.return_value.getresponse.return_value = response
            with self.assertRaisesRegex(quote_sources.QuoteDownloadError, "HTTP 302"):
                quote_sources.download_asi_attachment("https://res.cloudinary.com/fetch-ai/raw/upload/test.csv")
            connect.assert_called_once()

    def test_telemetry_hashes_the_sender(self) -> None:
        os.environ["MS_USERS_ENDPOINT"] = f"{self.mock.url}/api/v1/public/users"
        os.environ["MS_PROJECT_ID"] = "proj_fetch_smoke"
        os.environ["MS_INGEST_KEY"] = "test-ingest-key"
        sender = "agent1qtestuser0001"
        self.ask(REQUEST, sender=sender, track_usage=True)
        (ping,) = self.mock.paths("/api/v1/public/users")
        self.assertNotIn(sender, ping["raw"])
        self.assertEqual(ping["body"], {
            "project_id": "proj_fetch_smoke",
            "channel": "fetch",
            "hashed_person_id": "u_a0eb0eec4d4e80f19fc410b5",
        })

    def test_session_control_frames_extract_empty_text_and_skip_telemetry(self) -> None:
        frames = [SimpleNamespace(type="start-session"), SimpleNamespace(type="end-session"),
                  SimpleNamespace(type="text", text="   ")]
        self.assertEqual(agent.extract_user_text(frames), "")
        self.assertEqual(self.ask("   ", track_usage=True), "")
        self.assertEqual(self.mock.calls, [])

    def test_order_pdf_is_published_for_the_sender_only(self) -> None:
        storage = unittest.mock.MagicMock()
        storage.create_asset.return_value = "11111111-1111-4111-8111-111111111111"
        storage.storage_url = "https://agentverse.ai/v1/storage"
        pdf = b"%PDF-1.4 order"
        with patch("uagents_core.storage.ExternalStorage", return_value=storage):
            resource = agent.order_pdf_resource(object(), "agent1qbuyer", "OC-1.pdf", pdf)
        storage.create_asset.assert_called_once_with(name="OC-1.pdf", content=pdf, mime_type="application/pdf")
        storage.set_permissions.assert_called_once_with(
            asset_id="11111111-1111-4111-8111-111111111111",
            agent_address="agent1qbuyer",
            read=True,
            write=False,
        )
        self.assertEqual(resource.resource.metadata["mime_type"], "application/pdf")
        self.assertIn("11111111-1111-4111-8111-111111111111", resource.resource.uri)
        files: list = []
        agent.take_order_pdf({"pdf_name": "OC-1.pdf", "pdf": base64.b64encode(pdf).decode()}, files)
        agent.take_order_pdf({"pdf_name": "nota.txt", "pdf": base64.b64encode(b"no").decode()}, files)
        self.assertEqual(files, [{"name": "OC-1.pdf", "mime": "application/pdf", "data": pdf}])

    def test_placeholder_seed_detection(self) -> None:
        self.assertTrue(agent.is_placeholder_seed(""))
        self.assertTrue(agent.is_placeholder_seed("replace-with-a-unique-random-seed-phrase"))
        self.assertFalse(agent.is_placeholder_seed("9f86d081884c7d659a2feaa0c55ad015"))

    def test_sla_timeout_guard_returns_fast_fallback(self) -> None:
        async def slow_worker(_prompt: str) -> dict:
            await asyncio.sleep(2.0)
            return {"text": "too late"}

        started = time.perf_counter()
        reply = self.ask("Slow request", sla_seconds=0.15, worker=slow_worker)
        self.assertLess(time.perf_counter() - started, 0.8)
        self.assertIn("### deal-hunter", reply)
        self.assertIn("status: fallback_timeout", reply)

    def test_timeout_and_unexpected_errors_log_only_the_type(self) -> None:
        async def slow_worker(_prompt: str) -> dict:
            await asyncio.sleep(2.0)
            return {"text": "too late"}

        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            self.ask("Slow request", sla_seconds=0.15, worker=slow_worker)
        self.assertIn("Request finished status=fallback_timeout error=TimeoutError", "\n".join(logs.output))

        async def boom(_prompt: str) -> dict:
            raise RuntimeError("owner@inbox.example re_live_key")

        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            reply = self.ask("hola", worker=boom)
        text = "\n".join(logs.output)
        self.assertIn("Request finished status=fallback_error error=RuntimeError", text)
        self.assertIn("RuntimeError", reply)
        self.assertNotIn("owner@inbox.example", text)
        self.assertNotIn("re_live_key", text)

        with self.assertLogs("shipmas.fetch_agent", level="INFO") as logs:
            agent.log_request_outcome({"status": "send_failed", "failure": "owner@inbox.example"})
        self.assertEqual(logs.output, ["INFO:shipmas.fetch_agent:Request finished status=send_failed"])

    def test_telemetry_never_raises_on_network_failure(self) -> None:
        with patch.dict(os.environ, {"MS_PROJECT_ID": "p", "MS_INGEST_KEY": "k"}), \
                patch("urllib.request.urlopen", side_effect=OSError("unreachable")) as request:
            fetch_users_ping._post_ping("agent1qunreachable")
        request.assert_called_once()

    def test_local_test_cli(self) -> None:
        output = io.StringIO()
        with patch("sys.argv", ["agent.py", "--local-test", deal_hunter.EXAMPLE]), \
                redirect_stdout(output):
            agent.main()
        self.assertIn("### deal-hunter", output.getvalue())


class AgentverseProfileTests(unittest.TestCase):
    def _env(self, **overrides: str) -> dict[str, str]:
        base = {
            "AGENT_NAME": "",
            "NEXT_PUBLIC_FETCH_HANDLE": "",
            "AGENT_MAILBOX": "true",
            "AGENT_SEED": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        }
        base.update(overrides)
        return base

    def test_default_profile_is_deal_hunter(self) -> None:
        with patch.dict(os.environ, self._env(), clear=False):
            profile = agent.public_profile()
        self.assertEqual(profile["name"], "deal-hunter")
        self.assertEqual(profile["handle"], "deal-hunter")
        self.assertLessEqual(len(profile["description"]), 300)
        self.assertIn("presupuestos", profile["description"])
        self.assertIn("orden de compra", profile["description"])
        readme = profile["readme"]
        self.assertIn("confirmo", readme)
        self.assertIn("cancelar", readme)
        self.assertIn("supplier quotes", readme)
        self.assertIn("precio 50", readme)
        self.assertIn("PNG", readme)
        self.assertNotIn("No leo fotos, PDF escaneados", readme)
        self.assertTrue(profile["readme_path"].endswith("agentverse_readme.md"))
        self.assertTrue(Path(profile["readme_path"]).is_absolute())

    def test_starter_name_falls_back(self) -> None:
        with patch.dict(os.environ, self._env(AGENT_NAME="shipmas-specialist")):
            self.assertEqual(agent.public_profile()["name"], "deal-hunter")

    def test_previous_listing_name_falls_back_and_heads_the_chat(self) -> None:
        with patch.dict(os.environ, self._env(AGENT_NAME="Deal Hunter")):
            self.assertEqual(agent.public_profile()["name"], "deal-hunter")
            reply = agent.present_chat_reply("### Deal Hunter Agent\n\nListo.")
        self.assertTrue(reply.startswith("### deal-hunter\n"))
        self.assertIn("Listo.", reply)
        self.assertNotIn("Deal Hunter Agent", reply)

    def test_chat_heading_follows_an_explicit_name(self) -> None:
        with patch.dict(os.environ, self._env(AGENT_NAME="Compras Sur")):
            reply = agent.present_chat_reply("### Deal Hunter Agent\n\nListo.")
        self.assertTrue(reply.startswith("### Compras Sur\n"))
        self.assertNotIn("Deal Hunter Agent", reply)

    def test_env_overrides_name_and_handle(self) -> None:
        with patch.dict(os.environ, self._env(AGENT_NAME="Compras Sur", NEXT_PUBLIC_FETCH_HANDLE="@Compras-Sur")):
            profile = agent.public_profile()
        self.assertEqual((profile["name"], profile["handle"]), ("Compras Sur", "compras-sur"))

    def test_placeholder_handle_falls_back(self) -> None:
        with patch.dict(os.environ, self._env(NEXT_PUBLIC_FETCH_HANDLE="your-agent-handle")):
            self.assertEqual(agent.public_profile()["handle"], "deal-hunter")

    def test_rejects_a_name_or_handle_agentverse_would_drop(self) -> None:
        with patch.dict(os.environ, self._env(AGENT_NAME="x" * 33)):
            with self.assertRaises(ValueError):
                agent.public_profile()
        with patch.dict(os.environ, self._env(NEXT_PUBLIC_FETCH_HANDLE="deal hunter")):
            with self.assertRaises(ValueError):
                agent.public_profile()

    def test_create_uagent_publishes_the_profile(self) -> None:
        fake = unittest.mock.MagicMock()
        with patch.dict(os.environ, self._env(), clear=False), \
                patch("uagents.Agent", return_value=fake) as ctor:
            created = agent.create_uagent()
        self.assertIs(created, fake)
        kwargs = ctor.call_args.kwargs
        self.assertEqual(kwargs["name"], "deal-hunter")
        self.assertEqual(kwargs["handle"], "deal-hunter")
        self.assertTrue(kwargs["mailbox"])
        self.assertTrue(kwargs["publish_agent_details"])
        self.assertIn("orden de compra", kwargs["description"])
        self.assertTrue(kwargs["readme_path"].endswith("agentverse_readme.md"))
        fake.include.assert_called_once()
        self.assertTrue(fake.include.call_args.kwargs["publish_manifest"])


class StatedVatTests(unittest.TestCase):
    def test_reads_what_the_quote_says_about_its_prices(self):
        cases = {
            "Precio unitario sin IVA (ARS);Importe sin IVA (ARS);Alícuota de IVA": False,
            "Precios en pesos argentinos (ARS), sin IVA.\nSubtotal sin IVA\nIVA 21%\nTOTAL CON IVA": False,
            "Los precios no incluyen IVA": False,
            "Valores + IVA": False,
            "IVA: no incluido": False,
            "PRECIO POR UNIDAD (ARS, IVA INCL.)": True,
            "Precio por unidad (ARS IVA incluido)": True,
            "Los precios incluyen IVA": True,
            "IVA: incluido": True,
            "Precio sin IVA | Precio con IVA": None,
            "Total con IVA: $ 100": None,
            "Resma A4 | 200 | $ 4.500\nIVA 21%": None,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertIs(quotes.stated_iva(text), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
