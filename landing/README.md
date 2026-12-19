# Deal Hunter: landing

Página de venta y de prueba de [`fetch-agent/`](../fetch-agent/).

```bash
npm install
npm run dev
```

## Probar el producto

`/probar` abre un chat: pregunta qué querés comprar, pide los presupuestos de a uno y, si no tenés, arma tres de prueba. También se pueden subir de 2 a 5 archivos PDF, Excel (`.xls` o `.xlsx`), PNG, CSV, Markdown o texto. El navegador habla con `/api/agent`, que reenvía al agente.

- En desarrollo usa `http://127.0.0.1:8788`. Corré `python web.py` en `fetch-agent/`.
- Si tu agente local corre en el puerto 8791, iniciá la landing con `AGENT_API_URL=http://127.0.0.1:8791`.
- La configuración predeterminada de producción apunta a `https://deal-hunter-agent-api.vercel.app`.
- El agente solo envía órdenes a direcciones autorizadas. Para mostrar un envío en una demo, definí `PO_TEST_RECIPIENT` en el proyecto del agente.

## Qué le manda el front al agente

- El chat de `/probar` reenvía cada respuesta a `POST /message`.
- **Comparar presupuestos** reenvía a `POST /api-comparison`. OpenAI extrae los datos y, para los PDF, LlamaParse genera el Markdown antes de la extracción. El resultado incluye la matriz de precios por artículo.
- **Ver demo con 5 presupuestos** lee `GET /demo-comparison` y muestra el resultado precargado.
- La confirmación y la cancelación se reenvían a `POST /message`.

Las dos operaciones POST reciben este formato:

```json
{
  "text": "Necesito 200 resmas A4, comparame",
  "files": [{ "name": "presupuesto.pdf", "mime": "application/pdf", "data": "<base64>" }]
}
```

- Hasta 5 archivos y unos 2,8 MB en total.
- El PDF, el PNG, el `.xls` y el CSV van tal cual. El Excel (`.xlsx`) se convierte a texto en el navegador y va como `text/plain` (ver `app/probar/files.ts`).
- El campo «Qué necesitás comprar» es opcional. Si lo completás, va en `text` y permite evaluar si las ofertas cubren la cantidad pedida.
- **Moneda de comparación** permite elegir automática, ARS o USD para el análisis en vivo. Enviamos `comparison_currency` solo si elegís ARS o USD. El backend aplica una tasa de referencia de [ExchangeRate-API](https://www.exchangerate-api.com) o la que indiques para ARS/USD (`dólar: 1450`). La demo precargada sigue en ARS y la orden usa la moneda del proveedor.
- El proxy espera hasta 55 segundos en producción. El modo en vivo en desarrollo espera hasta 5 minutos.

## Estado de la versión publicada en main

- **Texto libre:** el agente publicado lo lee con OpenAI (`OPENAI_API_KEY`). Los de ejemplo (`public/ejemplos/`) usan líneas `Proveedor: …` y se leen sin el modelo. El botón de `/probar` descarga `presupuestos-de-ejemplo.zip`, una copia de los cinco `docs/presupuesto-*` (CSV y PDF); compararlos sí usa el modelo.
- **Límites que van a afectar a PDF largos:** cada archivo se corta en 6.000 caracteres (`quote_sources.py`) y al modelo llegan 12.000 en total (`deal_hunter.py`).
- **Posible conteo doble (visto en el código, sin probar):** un archivo con un título tipo «Presupuesto N° 1» puede contarse como dos presupuestos (`split_message` en `quotes.py`).

## Vercel

- **Root Directory:** `landing`
- **`NEXT_PUBLIC_AGENT_URL`** (opcional): perfil del agente en ASI:One. Si no está, los botones abren `https://asi1.ai/ai/deal-hunter-mdp`. Requiere volver a compilar.

## Antes de publicar en serio

- Las cifras salen del puntaje real del agente sobre el ejemplo de `fetch-agent/examples/` (ver `lib/data.ts`). Los proveedores son ficticios.
- El dashboard de la portada es ilustrativo.
- El botón «Confirmar orden» de la portada es una simulación y no envía nada.
