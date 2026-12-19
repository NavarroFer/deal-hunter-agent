# Deal Hunter Agent (`fetch-agent/`)

A Fetch.ai Agentverse agent for the **Get your agent hired** challenge. Give it 2 to 5 supplier quotes for one purchase: it compares them, picks the best one, writes the purchase order and emails it through [Resend](https://resend.com), returning the send ID as proof. The agent replies in Spanish.

## Try it: one-line prompt

```text
Necesito 200 resmas A4, comparame: Proveedor: Papelera Sur; Ítem: Resma A4 75g | 200 | $4.500; IVA: no incluido; Entrega: 3 días; Pago: 30 días; Validez: 31/01/2027; Email: ventas@papelerasur.example || Proveedor: OfiMax; Ítem: Resma A4 75g | 200 | $5.200; IVA: incluido; Entrega: 2 días; Pago: contado; Validez: 31/01/2027; Email: ventas@ofimax.example || Proveedor: Distribuidora Norte; Ítem: Resma A4 75g | 200 | $4.900; IVA: incluido; Entrega: 7 días; Pago: 50% anticipo; Email: ventas@norte.example
```

Then reply `confirmo`. Expected winner: **OfiMax**, ARS 49.000 cheaper than the most expensive quote once VAT is added. The same three quotes are in [`examples/`](./examples/).

## Web front end

```bash
.venv/bin/python web.py      # http://127.0.0.1:8788
```

Same logic as the chat agent: paste or attach the quotes, see the ranking, then send or cancel the order. Local only. "Enviar orden" sends a real email when Resend is configured.

### Demo de las cinco cotizaciones

Usá **Ver demo con 5 presupuestos** para probar cómo cambia el ranking al elegir una prioridad. Los datos de muestra salen de [comparacion-demo.json](examples/comparacion-demo.json). La demo usa la misma fórmula de puntaje que una comparación real, funciona sin claves y deshabilita el envío de órdenes.

Los [archivos de prueba](../docs) son tres CSV y dos PDF con los mismos diez artículos. También están las dos [copias Markdown](../docs/markdown), que se prepararon localmente a partir de los PDF. Para probar la lectura en vivo, adjuntá los tres CSV y los dos PDF. Si ya convertiste los PDF, podés adjuntar sus copias Markdown. Configurá el proveedor de IA con `OPENAI_API_KEY` o con `NEBIUS_API_KEY` y `NEBIUS_MODEL_ID` en `fetch-agent/.env`.

### Análisis en vivo

Adjuntá de dos a cinco cotizaciones y elegí **Comparar presupuestos** en `/probar` (o **Llamar a la API** en la web local de `web.py`). El botón usa OpenAI para identificar proveedores, precios y artículos equivalentes. Los PDF adjuntos pasan primero por LlamaParse y OpenAI recibe su Markdown. Los CSV, Markdown y TXT se envían como texto. El servidor calcula el IVA y el ranking y muestra qué artículos o cantidades difieren. La orden requiere confirmación por separado.

Configurá `OPENAI_API_KEY` y, para los PDF, `LLAMA_CLOUD_API_KEY` en `fetch-agent/.env`. Reiniciá `web.py` después de cambiar las claves o actualizar el código. La demo precargada sigue disponible para comparar sin credenciales.

### Convertir PDF a Markdown desde la terminal

Agregá `LLAMA_CLOUD_API_KEY` a `fetch-agent/.env` e instalá las dependencias con `python -m pip install -r requirements.txt` desde `fetch-agent`. También podés guardar la conversión como archivo para reutilizarla en otros análisis.

```sh
python pdf_to_markdown.py ../docs/presupuesto-insumos-atlantico.pdf ../docs/presupuesto-oficina-del-puerto.pdf --output-dir ../docs/llamaparse
```

El comando carga los PDF en LlamaParse y guarda una copia Markdown con las tablas de cada documento. Adjuntá los resultados `.md` al comparador. Las credenciales de LlamaParse y del proveedor de IA se configuran por separado. [Documentación de LlamaParse](https://developers.llamaindex.ai/llamaparse/parse/getting_started/).

## How it works

1. **Input:** pasted text, a markdown table, text/CSV/Excel/PDF/PNG attachments or `https` links. If the first message has fewer than 2 quotes, the chat asks one question at a time and compares when it has at least 2. If the buyer has no quotes, it can build three sample quotes with fictitious suppliers. The one-line example still ranks immediately.
2. **Reading:** quotes written as `Proveedor: ...` fields are parsed by local rules. Free text goes to the model (Nebius or OpenAI); it only extracts, and an email counts only if it appears in your text.
3. **Normalizing:** one currency (rate from your message, such as `dólar: 1450`, or open.er-api.com) with VAT included (21% when the quote gives no rate).
4. **Score:** price 50, delivery 25, payment terms 15, completeness 10. Expired or short-quantity quotes cannot win.
5. **Order:** on `confirmo`, an HTML purchase order is emailed and attached.

`run_specialist_task()` in [`agent.py`](./agent.py) is the entry point. Every run sends `ChatAcknowledgement` first and is capped by `AGENT_SLA_SECONDS` (15).

## Setup

```bash
cd fetch-agent
cp .env.example .env                 # skip if you already have one
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 agent.py
```

| `.env` variable | What it does |
| --- | --- |
| `AGENT_SEED` | Unique seed, gives the agent its address |
| `RESEND_API_KEY` | Required to send the order |
| `PO_TEST_RECIPIENT` | Demo mode: every order goes to this inbox |
| `PO_ALLOWED_RECIPIENTS` | Addresses or `@domains` that may receive orders, comma separated |
| `PO_FROM_EMAIL` | Sender on your verified domain (default `onboarding@resend.dev`, which only reaches your own inbox) |
| `PO_BUYER_NAME` | Buyer printed on the order (or write `Comprador: ...` in the chat) |
| `NEBIUS_API_KEY` + `NEBIUS_MODEL_ID`, or `OPENAI_API_KEY` | Needed only for free-text quotes |
| `MS_PROJECT_ID` + `MS_INGEST_KEY` | Merry Shipmas usage telemetry (sender is hashed) |

**Why recipients are restricted:** the agent is public. Without this, anyone could use your Resend account to email anyone. Sends are also limited to 3 per user per hour and 20 per day, and pending orders expire after 30 minutes. That state is in memory and resets on restart.

## Registration checklist

The public listing is `deal-hunter`, `@deal-hunter`, unless `AGENT_NAME` or `NEXT_PUBLIC_FETCH_HANDLE` say otherwise. `Deal Hunter` and `shipmas-specialist` count as unset. ASI:One chat replies open with that name. Connecting the mailbox publishes the description and the user README in [`agentverse_readme.md`](./agentverse_readme.md). That file is what a buyer reads on Agentverse. This README is for whoever runs the agent.

- [ ] `python3 register_stub.py` prints your agent address, @handle and profile URL.
- [ ] `python3 agent.py`, open the Agent Inspector URL, **Connect -> Mailbox**. That click writes the name, handle, description and README. Connect again after changing them.
- [ ] Test the one-line prompt in ASI:One.
- [ ] Paste the profile URL at `app.merryshipmas.com/ms/build`.

## Tests (offline, mocked)

```bash
.venv/bin/python -m unittest test_smoke test_feedback test_people
```

## Power-Up: feedback fix list (Nebius Token Factory)

Groups user feedback by topic and ranks the fixes (`severity 1-3 x number of items`). The model groups and rates; the code validates its JSON and does the ranking.

```bash
cd fetch-agent
python3 demo.py --offline     # simulated: no .env, no network, no key
```

Open <http://127.0.0.1:8787>, edit the sample, click **Build fix list**.

In the agent, send a message that starts with `feedback:`, one item per line.

### Go live

1. Put `NEBIUS_API_KEY` and an active `NEBIUS_MODEL_ID` (from the Token Factory catalog) in `.env`. Both are read server-side only.
2. Run `.venv/bin/python demo.py`. Each click calls `https://api.tokenfactory.nebius.com/v1` and uses credit. Without both values the demo stays simulated; an OpenAI key is not used for this feature.

### Verify model, latency and tokens

- The green badge shows the model name the API returned, the elapsed time of the call as measured by this server, and the API's `usage` counts. If the API sends no usage, it says "not reported". Nothing is estimated.
- Run one request, then compare those counts with the usage page of your Token Factory account for the same model and time.
- An orange badge means simulated: either no key, or the live call failed (the reason is shown).

### Share a public repo

1. Create a public repository under your own GitHub account (fork this one or start empty).
2. Stage only the project files, for example `git add fetch-agent`. `.env` is ignored by `.gitignore`; keep it that way. Do not stage local editor or agent settings (`.claude/`, `.mcp.json`, `.vscode/`).
3. Before pushing, run `git diff --cached --name-only` and confirm `fetch-agent/.env` is not listed. If a key is ever pushed, revoke it.
4. In your submission, link `fetch-agent/feedback.py` as the integration.

### 30-second walkthrough for a judge

- 0-5 s: "Messy feedback goes in, a ranked fix list comes out."
- 5-15 s: Click **Build fix list**. Point to the badge: live model, latency, tokens.
- 15-22 s: Point to rank 1 and open "Feedback in this topic": every fix traces back to real lines.
- 22-30 s: Add the line "I was charged twice", click again, show the list change.

If the badge is orange, say the result is simulated.

### Tests (offline, mocked)

```bash
.venv/bin/python -m unittest test_feedback test_smoke test_people
```

