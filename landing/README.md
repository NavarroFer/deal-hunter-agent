# Deal Hunter: landing

Página de venta de [`fetch-agent/`](../fetch-agent/), con cuatro temas para comparar.

```bash
npm install
npm run dev
```

| Tema | Link |
| --- | --- |
| Panel (por defecto) | `/?tema=panel` |
| Tabla de posiciones | `/?tema=tabla` |
| Talonario | `/?tema=talonario` |
| Afiche | `/?tema=afiche` |

## Probar el producto

`/probar` usa el agente publicado. El navegador habla con `/api/agent`, que reenvía al agente.

- Por defecto apunta a `https://deal-hunter-agent.vercel.app`.
- Para usar uno local: corré `python3 web.py` en `fetch-agent/` y poné `AGENT_API_URL=http://127.0.0.1:8788`.
- El agente solo envía órdenes a direcciones autorizadas. Para mostrar un envío en una demo, definí `PO_TEST_RECIPIENT` en el proyecto del agente.

## Vercel

- **Root Directory:** `landing`
- **`NEXT_PUBLIC_AGENT_URL`** (opcional): perfil del agente en ASI:One. Con la variable, el botón principal dice «Probar en ASI:One»; sin ella, lleva al código en GitHub. Requiere volver a compilar.

## Antes de publicar en serio

- Las cifras salen del puntaje real del agente sobre el ejemplo de `fetch-agent/examples/` (ver `lib/data.ts`). Los proveedores son ficticios.
- El dashboard del tema Panel es ilustrativo: el producto hoy es un chat y un front local.
- El botón «Confirmar orden» es una simulación y no envía nada.
- Cuando elijan un tema, conviene borrar los otros tres.
