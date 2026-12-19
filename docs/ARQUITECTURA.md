# Arquitectura

Deal Hunter Agent compara de 2 a 5 presupuestos de una compra, elige uno, arma la orden de compra y la manda por mail cuando el comprador confirma.

## Mapa

```text
Navegador ──> landing/ (Next.js, Vercel)
                  │  POST /api/agent  (proxy, misma cookie de sesión)
                  v
              fetch-agent/api/index.py (Vercel, Python) ──┐
                                                          │
ASI:One ──> fetch-agent/agent.py (uAgents, sandbox Luxor) ┼──> deal_hunter.py
                                                          │       ├─ quote_sources.py  (PDF, Excel, PNG, links)
fetch-agent/web.py (solo local) ──────────────────────────┘       ├─ quotes.py         (lectura y puntaje)
                                                                  ├─ llm_client.py     (modelo, opcional)
                                                                  └─ purchase_order.py (orden y Resend)
```

Las tres puertas de entrada reutilizan la lógica de `deal_hunter.py`. `run()` maneja el flujo habitual y la confirmación. `run_live()` procesa los adjuntos para OpenAI y usa el mismo ranking.

## Carpetas

| Carpeta | Qué es | ¿Es del producto? |
| --- | --- | --- |
| `fetch-agent/` | El agente y su API web | Sí |
| `landing/` | Página de venta y `/probar` | Sí |
| `.github/` | Deploy del agente a Luxor | Sí |
| `docs/` | Esta documentación | Sí |
| `nebius-open/` | Adaptadores TS y Python de ejemplo para Nebius | No: viene del starter y el producto no los importa |
| `ai-system/` | Plantillas del hackathon Merry Shipmas | No: son plantillas sin completar |

## Archivos de `fetch-agent/`

| Archivo | Qué hace |
| --- | --- |
| `deal_hunter.py` | Orquesta el chat: si faltan presupuestos pregunta de a uno, después compara, confirma o cancela |
| `quotes.py` | Lee presupuestos, normaliza moneda e IVA, puntúa. No usa la red |
| `quote_sources.py` | Convierte adjuntos (PDF, Excel, PNG, CSV, texto) y links `https` a texto. Los PNG y los PDF escaneados usan OCR |
| `purchase_order.py` | Mail y PDF de la orden (misma estética que la landing), destinatarios permitidos, límites y envío por Resend |
| `llm_client.py` | Cliente de Nebius Token Factory u OpenAI |
| `agent.py` | Agente uAgents: chat de ASI:One, ACK, tope de 15 s. Cada respuesta abre con el nombre público. Al confirmar, adjunta el PDF de la orden. Al conectar el mailbox publica nombre, @handle, descripción y README. Al terminar cada pedido loguea `Request finished status=...` y, si el envío falla, `http=` o `error=` |
| `agentverse_readme.md` | Texto del perfil en Agentverse, escrito para quien compara presupuestos |
| `web.py` + `web.html` | Servidor HTTP local y su página |
| `api/index.py` | Entrada de Vercel: reusa `web.py` y le da a cada navegador su propia sesión |
| `feedback.py` + `demo.py` + `demo.html` | Función aparte: agrupa feedback y lo prioriza |
| `fetch_users_ping.py` | Telemetría de uso (hashea el remitente) |
| `people.py` | Cuenta personas distintas del chat: guarda en `people.txt` un código por persona, no su dirección |
| `register_stub.py` | Imprime la dirección, el @handle y la URL del perfil en Agentverse |

## Recorrido de una compra

1. **Entrada.** Texto, tabla markdown, adjuntos (texto, CSV, Excel, PDF, PNG) o links `https`. Si hay más de un archivo o link, se leen a la vez. Si el mensaje no trae 2 presupuestos, el agente pregunta de a uno y guarda lo que ya recibió durante 30 minutos. Si no hay presupuestos reales, puede armar tres de prueba con proveedores inventados. El ejemplo de una línea sigue comparando en el primer mensaje.
2. **Separar.** `quotes.split_message` divide el mensaje en «qué necesito» y un bloque por presupuesto.
3. **Leer.** Si todos los bloques tienen campos `Proveedor: …` completos, se leen con reglas locales. Si no, y hay modelo configurado, el modelo extrae un JSON. Si queda menos de un segundo de plazo, no se llama al modelo. El modelo solo extrae: las cuentas y el ranking son código. Los montos se piden tal como figuran y el código los contrasta con el presupuesto: corrige un separador de miles leído como decimal, descarta un total que el modelo haya calculado y avisa si un monto no aparece. Un email que devuelva el modelo vale solo si aparece en el texto del usuario.
4. **Normalizar.** Una moneda (la cotización que diga el mensaje, o `open.er-api.com`) y con IVA (21% si el presupuesto no da la tasa). Si el documento dice que sus precios son con o sin IVA, eso pisa lo que haya respondido el modelo (`quotes.stated_iva`). Un total con IVA junto a precios sin IVA (o al revés) se reemplaza por la suma de los ítems. La tasa de referencia se reutiliza 10 minutos. Si falta más de una, se piden juntas.
5. **Puntuar.** Precio 50, entrega 25, pago 15, datos completos 10. No pueden ganar los vencidos ni los que cotizan menos cantidad que la pedida (esto último se evalúa solo en presupuestos de un ítem).
6. **Preguntar.** El ranking queda como orden pendiente de ese remitente durante 30 minutos. Si escribe otra cosa y no manda presupuestos nuevos, la orden sigue y el agente repite el ganador.
7. **Confirmar.** `confirmo` manda la orden por Resend y devuelve el ID de envío. `cancelar` la descarta.

## Estados de la respuesta

`run()` devuelve `{text, status, model, latency_ms}` y, cuando hubo ranking, `data`.

| `status` | Significa |
| --- | --- |
| `needs_input` | Falta el pedido o los presupuestos, no se pudieron leer o falta una cotización de moneda |
| `awaiting_confirmation` | Hay ganador y espera `confirmo` o `cancelar`. Un mensaje sin presupuestos nuevos vuelve a pedir lo mismo |
| `no_winner` | Ninguno es elegible |
| `sent` | Orden enviada por mail, con el PDF en la misma respuesta |
| `delivered` | El mail no estaba autorizado; la respuesta trae el PDF y la orden queda cerrada |
| `already_sent` | Se confirmó de nuevo una orden ya enviada o ya entregada |
| `send_failed` | No se envió; queda pendiente para reintentar |
| `nothing_pending` | No hay orden para confirmar o venció |
| `cancelled` | Cancelada, o no había nada que cancelar |

## API web

`POST /message` y `POST /api-comparison` aceptan `Content-Type: application/json`:

- `/message` compara presupuestos en el flujo habitual, sostiene el chat guiado y recibe `confirmo` o `cancelar`. Si todavía no hay ranking, la respuesta puede traer `intake` con el paso actual. La web puede indicar `preference` durante la toma de datos; se conserva hasta comparar y el resultado usa la misma revisión que el flujo de carga directa.
- `/api-comparison` analiza con OpenAI y convierte los PDF con LlamaParse. Devuelve, además, la matriz de precios unitarios.
- `GET /demo-comparison` entrega un ranking calculado sobre los datos de muestra. `preference` acepta un JSON con el nombre del modo o los pesos.
- `POST /api-comparison` acepta `preference` para elegir `balanced`, `price`, `delivery` o repartir 100 puntos enteros entre `precio`, `plazo`, `pago` y `completitud`. El mismo endpoint reordena una comparación abierta con `action: "rerank"` y su `comparison_id`, sin volver a extraer los archivos. Comparación y orden pendiente comparten la sesión en memoria de 30 minutos. La web confirma únicamente la revisión del ranking que se mostró al usuario.

Cuerpo para las operaciones POST:

```json
{
  "text": "Necesito 200 resmas A4, comparame",
  "comparison_currency": "USD",
  "files": [{ "name": "presupuesto.pdf", "mime": "application/pdf", "data": "<base64>" }]
}
```

`comparison_currency` es opcional y se usa en `/api-comparison`. Solo acepta `ARS` y `USD`; si se omite, se mantiene la selección automática. La comparación convierte los importes con la tasa de referencia de ExchangeRate-API o con el tipo de cambio que indicás para ARS/USD. El presupuesto y la orden conservan su moneda original.

- Hasta cinco archivos. El proxy de la landing acepta hasta 4 MB de cuerpo.
- La landing llama a `POST /api/agent` (`landing/app/api/agent/route.ts`), que elige la ruta del agente y guarda la cookie `dh_session`. El agente usa esa cookie para saber qué orden pendiente es de quién.
- En `/probar`, el `.xlsx` se convierte a texto en el navegador (`landing/app/probar/files.ts`). El PDF, el PNG y el `.xls` van tal cual. El chat de ASI:One lee `.xlsx` en el servidor.

## Frontend

| Archivo | Qué es |
| --- | --- |
| `app/page.tsx` | Portada: arma `components/hero.tsx` y `components/sections.tsx` |
| `app/components/client.tsx` | Botones de la portada (la confirmación ahí es una simulación) |
| `app/probar/` | Chat guiado, subida de archivos, ranking y confirmación |
| `app/History.tsx` (`/historial` y `/en/history`) | Historial por proveedor: cómo cambian total, precio por artículo, entrega, pago, datos y puntaje. Lee de Supabase desde el navegador, con RLS |
| `lib/history.ts`, `lib/supabase.ts` | Qué se guarda de cada comparación (`guardar_comparacion`) y la sesión |
| `app/probar/Account.tsx` | Login opcional con Google (Supabase Auth, desde el navegador). Comparar no depende de la sesión y el agente no la recibe |
| `app/PrivacyPage.tsx` (`/privacidad` y `/en/privacy`) | Política de privacidad. Si cambia qué datos se guardan o a qué servicios van, actualizala |
| `app/api/agent/route.ts` | Proxy hacia el agente |
| `lib/data.ts` | Cifras del ejemplo que muestra la portada. Salen del puntaje real: si cambia la fórmula, hay que actualizarlas |
| `app/globals.css` | Todo el estilo (tema Panel) |
| `public/logo.svg` | Logo (`logo.png` es la versión de 1024 px). `app/icon.svg` es la variante gruesa para la pestaña y `app/apple-icon.png`, la de iOS |

El contexto de producto está en [`landing/PRODUCT.md`](../landing/PRODUCT.md).

## Seguridad que ya está puesta

No la quites sin reemplazarla:

- **Destinatarios restringidos:** la orden solo sale a `PO_TEST_RECIPIENT` o a lo que diga `PO_ALLOWED_RECIPIENTS`.
- **Límites de envío:** 3 por hora por remitente y 20 por día.
- **Links:** solo `https` público; se rechazan direcciones privadas.
- **Prompts:** los presupuestos se tratan como datos, no como instrucciones.
- **Orden:** todo lo que viene del chat se escapa antes de entrar al HTML.
- **Navegador:** se exige JSON para forzar el preflight de CORS; el servidor local además valida el `Host`.
