# Desarrollo local

## Requisitos

- Python 3.12 (la versión que usa el deploy) para `fetch-agent/`.
- Node.js para `landing/`. Para los tests de `nebius-open/ts`, 22.18 o superior.

## Clonar y traer cambios

```bash
git clone https://github.com/NavarroFer/deal-hunter-agent.git
cd deal-hunter-agent
# si ya lo tenés:
git pull
```

El repo nació de [`nerdconf/shipmas-starter`](https://github.com/nerdconf/shipmas-starter). En el clon original puede aparecer como remoto `origin`, y el nuestro con otro nombre: mirá `git remote -v` antes de hacer push.

## Agente

```bash
cd fetch-agent
cp .env.example .env
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

| Para | Comando |
| --- | --- |
| Web local en `http://127.0.0.1:8788` | `.venv/bin/python web.py` |
| Un mensaje por consola, sin levantar el agente | `.venv/bin/python agent.py --local-test "…"` |
| Agente conectado a Agentverse | `.venv/bin/python agent.py` |
| Ver dirección y perfil en Agentverse | `.venv/bin/python register_stub.py` |
| Demo de feedback, sin red ni claves | `.venv/bin/python demo.py --offline` |

Ojo: con `RESEND_API_KEY` configurada, confirmar una orden **manda un mail de verdad**.

Si corrés `agent.py` con el mismo `AGENT_SEED` que el agente publicado, tenés el mismo agente dos veces. Usá un seed propio.

## Landing

```bash
cd landing
npm install
npm run dev
```

En desarrollo usa el agente local. Si levantaste `web.py` en un puerto distinto (por ejemplo, 8791), indicá la URL al iniciar Next.js:

```bash
AGENT_API_URL=http://127.0.0.1:8791 npm run dev
```

Luego abrí `/probar`. El agente pregunta qué querés comprar. Si no tenés presupuestos, **Armame tres de prueba** compara tres cotizaciones inventadas. **Ya tengo los archivos** abre la carga de 2 a 5 archivos. **Ver demo con 5 presupuestos** trae el resultado precargado. Para probar el flujo real con las cotizaciones de `docs/`, configurá las claves en `fetch-agent/.env`.

Para abrir la landing desde la red local, indicá el hostname o la IP, sin puerto, en `NEXT_ALLOWED_DEV_ORIGIN` dentro de `landing/.env.local` y reiniciá Next.js. Esto habilita HMR y los demás recursos de desarrollo para ese host.

### Idiomas de la web

La portada y la comparación están en español en `/` y `/probar`, y en inglés en
`/en` y `/en/probar`. El selector abre la misma pantalla en el otro idioma. Las
dos rutas comparten los componentes, el proxy de la API y el ranking. Al cambiar
de idioma se abre una página nueva, así que conviene hacerlo antes de cargar archivos.

El idioma ajusta la presentación de montos y puntajes. La moneda de comparación
se elige por separado. Los documentos del proveedor, los PDF de orden y los
detalles originales del agente pueden seguir en español.

## Tests

```bash
# Agente (sin red externa, con servidores simulados)
cd fetch-agent && .venv/bin/python -m unittest test_smoke test_feedback test_people

# Landing: compila y chequea tipos (no tiene tests)
cd landing && npm run build

# Adaptadores de Nebius
cd nebius-open && python3 python/test_smoke.py && node ts/smoke.test.ts
```

## Variables de entorno

Los valores van en `.env` (ignorado por git). Las del agente se leen en `fetch-agent/`.

| Variable | Para qué |
| --- | --- |
| `AGENT_SEED` | Obligatoria para `agent.py`: define la dirección del agente |
| `AGENT_NAME`, `AGENT_PORT`, `AGENT_MAILBOX` | Nombre público (por defecto `deal-hunter`, también si quedó `shipmas-specialist` o `Deal Hunter`; hasta 32 caracteres), puerto (8001) y mailbox. Con el mailbox prendido, al conectar en el inspector se publican la descripción y el README de `fetch-agent/agentverse_readme.md`. Las respuestas del chat de ASI:One abren con ese nombre |
| `AGENT_ENDPOINT` | URL pública `https` del webhook. Si está puesta, el agente la anuncia y no abre el inspector. La usa el sandbox `deal-hunter-mdp`, que recibe por Luxor y tiene el mailbox apagado |
| `AGENT_SLA_SECONDS` | Tope de respuesta del chat (15) |
| `ALLOW_DEV_SEED` | `true` permite arrancar con el seed de desarrollo |
| `RESEND_API_KEY` | Necesaria para enviar la orden |
| `PO_TEST_RECIPIENT` | Modo demo: todas las órdenes van a esta casilla |
| `PO_ALLOWED_RECIPIENTS` | Direcciones o `@dominios` que pueden recibir órdenes, separados por coma |
| `PO_FROM_EMAIL` | Remitente (por defecto `onboarding@resend.dev`, que solo llega a la casilla dueña de la cuenta) |
| `PO_BUYER_NAME` | Comprador que figura en la orden |
| `NEBIUS_API_KEY`, `NEBIUS_MODEL_ID` | Modelo para leer texto libre |
| `NEBIUS_BASE_URL`, `NEBIUS_MODEL` | Otra URL; `NEBIUS_MODEL` es un alias viejo |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | Alternativa a Nebius en el flujo habitual. **Comparar presupuestos** en `/probar` usa OpenAI directamente |
| `LLAMA_CLOUD_API_KEY` | Conversión de PDF a Markdown y OCR de PNG o PDF escaneados |
| `LLM_TIMEOUT_SECONDS` | Tope de la llamada al modelo (12) |
| `MS_PROJECT_ID`, `MS_INGEST_KEY` | Telemetría de Merry Shipmas |
| `MS_USERS_ENDPOINT`, `MS_TELEMETRY_DEBUG` | Ajustes de la telemetría |
| `NEXT_PUBLIC_FETCH_HANDLE` | @handle público (por defecto `deal-hunter`). Minúsculas, números y guiones, hasta 40 caracteres. Vacío o `your-agent-handle` usa el de defecto |

De la landing:

| Variable | Para qué |
| --- | --- |
| `AGENT_API_URL` | A qué agente reenvía el proxy |
| `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Login opcional con Google en `/probar`. En local van en `landing/.env.local`. Solo la clave publicable (`sb_publishable_…`), nunca la secreta: estas variables llegan al navegador. Ver [DESPLIEGUE.md](DESPLIEGUE.md) |
| `NEXT_PUBLIC_AGENT_URL` | Perfil en ASI:One; cambia el botón secundario y el enlace «El agente» del final. Si falta, usa `https://asi1.ai/ai/deal-hunter-mdp`. Requiere volver a compilar |

## Flujo de trabajo

1. Rama nueva desde `main`.
2. Tests en verde.
3. Pull request a `main`.

Mergear a `main` **publica en producción**: ver [DESPLIEGUE.md](DESPLIEGUE.md).

No subas `.env`, `.claude/`, `.mcp.json` ni `.vscode/`. El repo es público.
