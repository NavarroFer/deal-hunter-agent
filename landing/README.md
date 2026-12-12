# Deal Hunter: landing

Página de venta y de prueba de [`fetch-agent/`](../fetch-agent/).

```bash
npm install
npm run dev
```

## Probar el producto

`/probar` recibe los presupuestos como archivos (PDF o Excel; también CSV, texto o texto pegado) y usa el agente publicado. El navegador habla con `/api/agent`, que reenvía al agente.

- Por defecto apunta a `https://deal-hunter-agent-api.vercel.app`.
- Para usar uno local: corré `python3 web.py` en `fetch-agent/` y poné `AGENT_API_URL=http://127.0.0.1:8788`.
- El agente solo envía órdenes a direcciones autorizadas. Para mostrar un envío en una demo, definí `PO_TEST_RECIPIENT` en el proyecto del agente.

## Qué le manda el front al agente

`POST /message`:

```json
{
  "text": "Necesito 200 resmas A4, comparame",
  "files": [{ "name": "presupuesto.pdf", "mime": "application/pdf", "data": "<base64>" }]
}
```

- Hasta 5 archivos y unos 2,8 MB en total.
- El PDF y el CSV van tal cual. El Excel (`.xlsx`) se convierte a texto en el navegador y va como `text/plain` (ver `app/probar/files.ts`).
- `text` puede venir vacío: el campo «Qué necesitás comprar» es opcional.
- El front espera la respuesta hasta 55 segundos.

## Qué falta del lado del agente

- **PDF y Excel de proveedores reales:** el agente publicado no tiene modelo configurado, así que solo entiende archivos con líneas como `Proveedor: …`, `Ítem: …`, `Entrega: …`. Los de ejemplo (`public/ejemplos/`) están escritos así.
- **Límites que van a afectar a PDF largos:** cada archivo se corta en 6.000 caracteres (`quote_sources.py`) y al modelo llegan 12.000 en total (`deal_hunter.py`).
- **Posible conteo doble (visto en el código, sin probar):** un archivo con un título tipo «Presupuesto N° 1» puede contarse como dos presupuestos (`split_message` en `quotes.py`).

## Vercel

- **Root Directory:** `landing`
- **`NEXT_PUBLIC_AGENT_URL`** (opcional): perfil del agente en ASI:One. Con la variable, el botón secundario dice «Abrirlo en ASI:One»; sin ella, «Ver el código». Requiere volver a compilar.

## Antes de publicar en serio

- Las cifras salen del puntaje real del agente sobre el ejemplo de `fetch-agent/examples/` (ver `lib/data.ts`). Los proveedores son ficticios.
- El dashboard de la portada es ilustrativo.
- El botón «Confirmar orden» de la portada es una simulación y no envía nada.
