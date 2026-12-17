import unittest
from pathlib import Path
from unittest.mock import patch

import deal_hunter
import quote_sources
import quotes


_DOCS = Path(__file__).resolve().parent.parent / "docs"

_PYPDF7_ATLANTICO = """
INSUMOS ATLÁNTICO
Cotización mayorista de librería
IA-0267
12/12/2026
ENTREGA
4 días hábiles
PAGO
Transferencia a 15 días
VALIDEZ
31/01/2027
Precios en pesos argentinos (ARS), sin IVA.
ARTÍCULO CANT. UNITARIO IMPORTE
Papel oficio 75 g/m² · resma de 500 hojas 40 $ 6.040,00 $ 241.600,00
Papel A4 75 g/m² · resma de 500 hojas 200 $ 4.680,00 $ 936.000,00
Papel A4 80 g/m² · resma de 500 hojas 35 $ 5.190,00 $ 181.650,00
Carpeta A4 · dos anillos 50 $ 2.780,00 $ 139.000,00
Fundas A4 perforadas · paquete de 100 12 $ 5.150,00 $ 61.800,00
Cinta adhesiva transparente · 18 mm x 30 m 36 $ 795,00 $ 28.620,00
Notas adhesivas 76 x 76 mm · taco de 100 40 $ 1.070,00 $ 42.800,00
Grapas 26/6 · caja de 1000 20 $ 990,00 $ 19.800,00
Bolígrafo azul · punta 1 mm 120 $ 360,00 $ 43.200,00
Marcador indeleble fino · negro 30 $ 1.160,00 $ 34.800,00
Subtotal sin IVA $ 1.729.270,00
IVA 21% $ 363.146,70
TOTAL CON IVA $ 2.092.416,70
Cotización ficticia para pruebas 1 / 1
""".strip()

_PYPDF7_PUERTO = """
Oficina del Puerto
Presupuesto de insumos de oficina
PROPUESTA OP-148
Emitida el 12/12/2026
Entrega estimada: 5 días hábiles
Pago contra entrega · Vigencia hasta el 31/01/2027
PRECIO POR UNIDAD (ARS, IVA INCL.)
01 $ 1.490,00Fibra permanente fina, color negro Cantidad cotizada: 30
02 $ 5.990,00Pack de cien folios A4 Cantidad cotizada: 12
03 $ 980,00Rollo de cinta transparente, 18 mm x 30 m Cantidad cotizada: 36
04 $ 6.070,00Resma para impresora A4, 80 g, 500 hojas Cantidad cotizada: 35
05 $ 1.140,00Broches de abrochadora 26/6, caja de mil Cantidad cotizada: 20
06 $ 420,00Lapicera de tinta azul, 1 mm Cantidad cotizada: 120
07 $ 7.280,00Resma tamaño oficio, 75 g, 500 hojas Cantidad cotizada: 40
08 $ 3.500,00Carpeta de dos aros para A4 Cantidad cotizada: 50
09 $ 5.390,00Resma para impresora A4, 75 g, 500 hojas Cantidad cotizada: 200
10 $ 1.220,00Notas pegables, 76 x 76 mm, 100 hojas Cantidad cotizada: 40
TOTAL DEL PEDIDO · IVA INCLUIDO $ 2.030.510,00
Cotización ficticia para pruebas 1 / 1
""".strip()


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

    def test_collapsed_pdf_text_ranks_without_calling_the_model(self) -> None:
        # pypdf 7 joins each table row into one line. The published API installs that version.
        files = [
            _file("presupuesto-ofimax.csv"),
            ("atlantico.txt", "text/plain", _PYPDF7_ATLANTICO.encode()),
            ("puerto.txt", "text/plain", _PYPDF7_PUERTO.encode()),
        ]
        with patch("deal_hunter.complete_sync") as model:
            result = deal_hunter.run(
                "Comparame estos presupuestos", sender="pypdf7", load_attachments=lambda: files,
            )
        model.assert_not_called()
        self.assertEqual(result["status"], "awaiting_confirmation")
        self.assertEqual(result["model"], "reglas locales")
        rows = {row["supplier"]: row for row in result["data"]["rows"]}
        self.assertEqual(result["data"]["winner"], "OfiMax")
        self.assertAlmostEqual(rows["Insumos Atlántico"]["total"], 2_092_416.70)
        self.assertAlmostEqual(rows["Oficina del Puerto"]["total"], 2_030_510)
        self.assertEqual(rows["Insumos Atlántico"]["delivery_days"], 4)
        self.assertEqual(rows["Oficina del Puerto"]["payment"], "Pago contra entrega")
        self.assertEqual(len(quotes.quotes_from_document(_PYPDF7_ATLANTICO)[0].items), 10)
        self.assertEqual(len(quotes.quotes_from_document(_PYPDF7_PUERTO)[0].items), 10)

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
