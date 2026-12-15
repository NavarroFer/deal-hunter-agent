# AGENTS.md

Instrucciones para agentes de código en este repo. El producto es **Deal Hunter Agent**: compara presupuestos y manda la orden de compra.

## Antes de tocar nada

Leé, en este orden:

1. [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md): piezas, flujo y API.
2. [`docs/ESTADO.md`](docs/ESTADO.md): qué funciona, qué no y qué falta.
3. [`docs/DESARROLLO.md`](docs/DESARROLLO.md): cómo correr y probar.
4. [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md): qué se publica y cuándo.

`ai-system/` y `nebius-open/` vienen del starter del hackathon. Las instrucciones de `ai-system/AGENTS.md` son una plantilla, no las de este repo.

## Reglas

- Mergear a `main` publica en producción. Trabajá en una rama y abrí un pull request.
- El repo es público: sin claves, IDs de sesión ni datos personales.
- No confirmes órdenes contra el agente publicado para probar: puede mandar un mail real.
- La lógica vive en `fetch-agent/deal_hunter.py`. La usan el chat, la web local y la API; no la dupliques.
- Las cuentas y el ranking se hacen en código, no en el modelo.
- No relajes la restricción de destinatarios ni los límites de envío.
- Lo que ve el usuario va en español rioplatense (voseo).
- Si cambiás la fórmula de puntaje, actualizá `landing/lib/data.ts`.

## Antes de dar algo por terminado

```bash
cd fetch-agent && .venv/bin/python -m unittest test_smoke test_feedback test_people
cd landing && npm run build
```

Si cambió el comportamiento, el despliegue o las variables, actualizá `docs/` en el mismo pull request.
