import unittest
from pathlib import Path
from unittest.mock import patch

import deal_hunter
import quote_sources
import quotes


_DOCS = Path(__file__).resolve().parent.parent / "docs"


def _file(name: str) -> tuple[str, str, bytes]:
    data = (_DOCS / name).read_bytes()
    if name.endswith(".csv"):
        data = data.replace(b"\n", b"\r\n")
    mime = "application/pdf" if name.endswith(".pdf") else "text/csv"
    return name, mime, data


class DocumentQuoteTests(unittest.TestCase):
    def test_three_sample_files_rank_without_calling_the_model(self) -> None:
        files = [
            _file("presupuesto-ofimax.csv"),
            _file("presupuesto-insumos-atlantico.pdf"),
            _file("presupuesto-oficina-del-puerto.pdf"),
        ]
        with patch("deal_hunter.complete_sync") as model:
            result = deal_hunter.run(
                "Comparame estos presupuestos", sender="docs", load_attachments=lambda: files,
            )
        model.assert_not_called()
        self.assertNotIn("más de 5", result["text"])
        self.assertNotIn("No pude leer", result["text"])
        self.assertEqual(result["status"], "awaiting_confirmation")
        self.assertEqual(result["model"], "reglas locales")
        rows = {row["supplier"]: row for row in result["data"]["rows"]}
        self.assertEqual(set(rows), {"OfiMax", "Insumos Atlántico", "Oficina del Puerto"})
        self.assertEqual(result["data"]["winner"], "OfiMax")
        self.assertAlmostEqual(rows["OfiMax"]["total"], 2_019_650)
        self.assertAlmostEqual(rows["Insumos Atlántico"]["total"], 2_092_416.70)
        self.assertAlmostEqual(rows["Oficina del Puerto"]["total"], 2_030_510)
        self.assertEqual(rows["OfiMax"]["delivery_days"], 2)
        self.assertEqual(rows["Insumos Atlántico"]["delivery_days"], 4)
        self.assertEqual(rows["Oficina del Puerto"]["payment"], "Pago contra entrega")

    def test_each_sample_file_keeps_its_ten_items(self) -> None:
        expectations = {
            "presupuesto-ofimax.csv": ("OfiMax", True),
            "presupuesto-papelera-sur.csv": ("Papelera Sur", False),
            "presupuesto-distribuidora-norte.csv": ("Distribuidora Norte", True),
        }
        for name, (supplier, iva) in expectations.items():
            text = quote_sources.to_text(_file(name)[2], "text/csv")
            (quote,) = quotes.quotes_from_document(text)
            self.assertEqual(quote.supplier, supplier)
            self.assertEqual(len(quote.items), 10)
            self.assertEqual(quote.iva_included, iva)
        for name, supplier in (
            ("presupuesto-insumos-atlantico.pdf", "Insumos Atlántico"),
            ("presupuesto-oficina-del-puerto.pdf", "Oficina del Puerto"),
        ):
            text = quote_sources.to_text((_DOCS / name).read_bytes(), "application/pdf")
            (quote,) = quotes.quotes_from_document(text)
            self.assertEqual(quote.supplier, supplier)
            self.assertEqual(len(quote.items), 10)
            self.assertIs(quote.iva_included, name.endswith("puerto.pdf"))

    def test_section_breaks_inside_a_file_are_not_extra_quotes(self) -> None:
        chopped = "\n".join(f"Presupuesto {number}\ntexto {number}" for number in range(1, 8)).encode()
        files = [
            ("a.txt", "text/plain", chopped),
            ("b.txt", "text/plain", chopped),
        ]
        result = deal_hunter.run("Comparame", sender="sections", load_attachments=lambda: files)
        self.assertNotIn("más de 5", result["text"])


if __name__ == "__main__":
    unittest.main()
