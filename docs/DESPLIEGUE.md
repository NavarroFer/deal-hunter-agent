# Despliegue

Datos verificados el 2026-12-12.

## Qué corre dónde

| Pieza | Dónde | Dirección | Se publica cuando |
| --- | --- | --- | --- |
| Web (`landing/`) | Vercel, proyecto `deal-hunter-landing` | <https://deal-hunter-agent.vercel.app> | Entra un cambio a `main` |
| API del agente (`fetch-agent/api`) | Vercel, proyecto `deal-hunter-agent` | <https://deal-hunter-agent-api.vercel.app> | Entra un cambio a `main` |
| Agente de chat (`fetch-agent/agent.py`) | Sandbox de Luxor | Agentverse / ASI:One | Entra a `main` un cambio en `fetch-agent/` o en el deploy |

**Cuidado con los nombres, están cruzados:** el dominio `deal-hunter-agent` es la **web**, y el proyecto de Vercel `deal-hunter-agent` es el **agente** (dominio `deal-hunter-agent-api`).

## Vercel

Los dos proyectos se publican desde GitHub.

- **Web:** Root Directory `landing`, framework Next.js. No necesita variables.
- **Agente:** publica `fetch-agent/`, con la configuración de `fetch-agent/vercel.json`. Instala solo `api/requirements.txt`: si el agente importa una librería nueva, hay que sumarla también ahí. Las variables se cargan en el panel del proyecto.
- Un build del agente puede figurar como `Canceled by Ignored Build Step` cuando el cambio no lo toca. Es esperable.

`.vercelignore` del agente debe tener **solo exclusiones**. En builds desde Git, Vercel lo aplica a todo el repo: una lista «ignorar todo y reincluir» publica un agente vacío.

## Luxor

El workflow [`deploy-agent-luxor.yml`](../.github/workflows/deploy-agent-luxor.yml):

1. Corre los tests con Python 3.12.
2. Instala la CLI de Luxor.
3. Empaqueta `fetch-agent/` y lo copia al sandbox.
4. Ejecuta [`update.sh`](../.github/luxor/update.sh): instala dependencias, respalda, reemplaza el código y reinicia. Si el proceso nuevo no sigue vivo, repone la versión anterior.

También se puede lanzar a mano desde GitHub Actions (solo sobre `main`).

En GitHub (Settings > Secrets and variables > Actions) necesita:

- Secreto `LUXOR_API_KEY`
- Variable `LUXOR_SESSION_ID`

**Lo que no está en el repo:** cómo crear el sandbox. `update.sh` da por hecho que ya existen `/home/tenki/fetch-agent/.venv` y un proceso supervisor que relanza `.venv/bin/python -u agent.py` y tiene las claves en su entorno. Si el sandbox se borra, hay que rearmarlo a mano. Un cambio de claves se hace en el supervisor, no en este repo.

## Verificar después de publicar

1. En `/probar`, **Ver demo con 5 presupuestos** muestra el ranking precargado (ganador esperado: OfiMax). Para probar el análisis en vivo, adjuntá dos cotizaciones de `docs/` y tocá **Comparar presupuestos**.
2. La Action «Deploy del agente a Luxor» terminó en verde.
3. El agente responde en ASI:One en menos de 15 segundos. La confirmación hay que mandarla al agente («Chat with Agent» o el @handle). «To: ASI:One» puede contestar sin llamarlo, y en ese caso no sale el mail.
4. En un chat directo con el agente, adjuntá `presupuesto-insumos-atlantico.pdf` y `presupuesto-distribuidora-norte.csv` de `docs/`. Pedile que compare: tiene que leer ambos y devolver el ranking. Respondé `cancelar` si queda una orden pendiente.

## Volver atrás

- **Vercel:** promover el deploy anterior desde el panel.
- **Luxor:** revertir el commit en `main`; la Action publica la versión previa.
