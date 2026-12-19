# Despliegue

Datos verificados el 2026-12-12.

## Qué corre dónde

| Pieza | Dónde | Dirección | Se publica cuando |
| --- | --- | --- | --- |
| Web (`landing/`) | Vercel, proyecto `deal-hunter-landing` | <https://deal-hunter-agent.vercel.app> | Entra un cambio a `main` |
| API del agente (`fetch-agent/api`) | Vercel, proyecto `deal-hunter-agent` | <https://deal-hunter-agent-api.vercel.app> | Entra un cambio a `main` |
| Agente de chat (`fetch-agent/agent.py`) | Sandbox de Luxor | Agentverse / ASI:One | Entra a `main` un cambio en `fetch-agent/` o en el deploy |
| Base de datos (`supabase/migrations`) | Supabase | la usa la web | Entra a `main` un cambio en `supabase/` |

**Cuidado con los nombres, están cruzados:** el dominio `deal-hunter-agent` es la **web**, y el proyecto de Vercel `deal-hunter-agent` es el **agente** (dominio `deal-hunter-agent-api`).

## Vercel

Los dos proyectos se publican desde GitHub.

- **Web:** Root Directory `landing`, framework Next.js. No necesita variables para funcionar. Los botones de ASI:One usan `https://asi1.ai/ai/deal-hunter-mdp` salvo que cargues `NEXT_PUBLIC_AGENT_URL`.
- **Login con Google (opcional):** `NEXT_PUBLIC_SUPABASE_URL` y `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` en el proyecto de la web. Sin las dos, el botón no aparece. Cargalas **después** de habilitar Google en Supabase (si no, el botón lleva a un error) y volvé a publicar: se leen al compilar.
  1. En Google Cloud, un cliente OAuth web con `https://<proyecto>.supabase.co/auth/v1/callback` como URI de redirección, y la app publicada «En producción» (en «Testing» solo entran los usuarios de prueba). Para publicarla, en la marca van la página principal `https://deal-hunter-agent.vercel.app`, la privacidad `https://deal-hunter-agent.vercel.app/privacidad` y el dominio `deal-hunter-agent.vercel.app`; sin logo, que pide verificación.
  2. En Supabase, Authentication: habilitar el proveedor Google con ese Client ID y secreto, y en URL Configuration agregar `https://deal-hunter-agent.vercel.app/probar`, `https://deal-hunter-agent.vercel.app/en/probar`, `http://localhost:3000/probar` y `http://localhost:3000/en/probar`.
  3. Las tablas (`clientes`, proveedores, comparaciones, presupuestos) las crean las migraciones: ver [Base de datos](#base-de-datos).
- **Agente:** publica `fetch-agent/`, con la configuración de `fetch-agent/vercel.json`. Instala solo `api/requirements.txt`: si el agente importa una librería nueva, hay que sumarla también ahí. Las variables se cargan en el panel del proyecto.
- Un build del agente puede figurar como `Canceled by Ignored Build Step` cuando el cambio no lo toca. Es esperable.

`.vercelignore` del agente debe tener **solo exclusiones**. En builds desde Git, Vercel lo aplica a todo el repo: una lista «ignorar todo y reincluir» publica un agente vacío.

## Base de datos

El workflow [`migrar-db.yml`](../.github/workflows/migrar-db.yml) aplica con `supabase db push` las migraciones de `supabase/migrations` que todavía no estén aplicadas. También se puede lanzar a mano desde GitHub Actions.

Necesita el secreto `SUPABASE_DB_URL`: la cadena de conexión **Session pooler** (botón «Connect» del proyecto) con la contraseña de la base. La conexión directa no sirve, porque solo tiene IPv6 y los runners de GitHub no. Si la contraseña tiene símbolos, van codificados para URL.

```bash
gh secret set SUPABASE_DB_URL --repo NavarroFer/deal-hunter-agent
```

Cada cambio de esquema es un archivo nuevo, `AAAAMMDDHHMMSS_nombre.sql`. No edites una migración ya aplicada.

El workflow y Vercel arrancan a la vez con el merge: si una pantalla nueva depende de una tabla nueva, puede fallar durante un minuto.

## Luxor

El workflow [`deploy-agent-luxor.yml`](../.github/workflows/deploy-agent-luxor.yml):

1. Corre los tests con Python 3.12.
2. Instala la CLI de Luxor.
3. Empaqueta `fetch-agent/` y lo copia al sandbox.
4. Ejecuta [`update.sh`](../.github/luxor/update.sh): instala dependencias, respalda, reemplaza el código y reinicia. Si el proceso nuevo no sigue vivo, repone la versión anterior.

También se puede lanzar a mano desde GitHub Actions (solo sobre `main`).

En GitHub (Settings > Secrets and variables > Actions) necesita:

- Secreto `LUXOR_API_KEY`. Es de la misma cuenta de Luxor que ve los dos sandboxes. No hace falta otra clave por instancia.
- Variable `LUXOR_SESSION_ID`. Desde el 2026-12-12 a las 16:27 UTC apunta al sandbox `deal-hunter-mdp`.

Ese sandbox se creó el 2026-12-12 a las 18:49 UTC, después de que la variable se hubiera cargado a las 16:07 UTC con el sandbox anterior `deal-hunter-agent`. Por eso los deploys de esa tarde, incluido el de las 19:21 UTC, actualizaron la instancia vieja. El deploy manual [49016408565](https://github.com/NavarroFer/deal-hunter-agent/actions/runs/49016408565) ya publicó `main` en `deal-hunter-mdp`. El primero de esa corrida falló porque al virtualenv le faltaba `pip`; se instaló y el segundo terminó bien.

`deal-hunter-agent` quedó en pausa. El snapshot vence el 2026-12-19 a las 19:31 UTC. Mientras esté pausado, el agente personal de Agentverse no responde, porque sigue apuntando a ese sandbox.

En `deal-hunter-mdp` el código vive en `/home/tenki/app`, con un enlace `/home/tenki/fetch-agent` para que `update.sh` lo encuentre. Lo reinicia el servicio systemd `deal-hunter-team` (`Restart=always`), que ejecuta el mismo ciclo `.venv/bin/python -u agent.py` que espera el script. El proceso que quedó corriendo anuncia el webhook en el código. `AGENT_ENDPOINT` ya está en el `.env` privado. Cuando este cambio entre a `main`, el deploy lo va a leer de ahí. Hasta ese merge, un deploy automático vuelve a publicar el agente sin la URL pública.

**Lo que no está en el repo:** cómo crear el sandbox. `update.sh` da por hecho que ya existen `/home/tenki/fetch-agent/.venv` (con `pip`) y un proceso supervisor que relanza `.venv/bin/python -u agent.py` y tiene las claves en su entorno. Si el sandbox se borra, hay que rearmarlo a mano. Un cambio de claves se hace en el supervisor, no en este repo.

## Revisión del 2026-12-12

En Vercel no hubo una instancia nueva después de las 13:07 ART. Los dos proyectos ya existían y el push a `main` de esa tarde los publicó:

| Proyecto | Producción | Último deploy de ese día |
| --- | --- | --- |
| `deal-hunter-landing` | <https://deal-hunter-agent.vercel.app> | 16:16 ART |
| `deal-hunter-agent` | <https://deal-hunter-agent-api.vercel.app> | 16:21 ART |

No hay otra variable de destino que cambiar ni un proyecto viejo que apagar.

## Agente en el team de Agentverse

Desde el 2026-12-14 el agente está registrado en el team `deal-hunter-mdp` como [@deal-hunter-mdp](https://asi1.ai/ai/deal-hunter-mdp), dirección `agent1qduwkeg4zpedpqne5wjppl25cuh7sxlp6uy7k7k3jwvwxgq2pp9kczafyrs`, y corre en el sandbox `deal-hunter-mdp` sin mailbox (usa `AGENT_ENDPOINT`). El agente personal `@deal-hunter` (`agent1qvm…`) es el anterior. Las keywords de Insights van en inglés: Agentverse y ASI:One buscan en ese idioma.

## Cuántas personas usaron el agente

Desde que se publica `people.py`, el servidor del agente guarda un código por cada persona que le escribe por chat (incluye las pruebas del team). Para contarlas, con la CLI de Luxor:

```bash
luxor sandbox exec --session "$LUXOR_SESSION_ID" --timeout 1m -c 'cat /home/tenki/app/people.txt 2>/dev/null | wc -l'
```

`LUXOR_SESSION_ID` es la variable del repo (Settings > Secrets and variables > Actions). Si se cambia `AGENT_SEED`, cada persona vuelve a contarse.

## Verificar después de publicar

1. En `/probar`, el chat pregunta qué querés comprar. **Armame tres de prueba** tiene que mostrar a OfiMax y avisar que son presupuestos inventados. **Ya tengo los archivos** → **Ver demo con 5 presupuestos** muestra el ranking precargado (ganador esperado: OfiMax). Para probar el análisis en vivo, adjuntá dos cotizaciones de `docs/` y tocá **Comparar presupuestos**. No confirmes una orden contra el agente publicado.
2. La Action «Deploy del agente a Luxor» terminó en verde.
3. El agente responde en ASI:One en menos de 15 segundos. La confirmación hay que mandarla al agente («Chat with Agent» o el @handle). «To: ASI:One» puede contestar sin llamarlo, y en ese caso no sale el mail.
4. En un chat directo con el agente, adjuntá `presupuesto-insumos-atlantico.pdf` y `presupuesto-distribuidora-norte.csv` de `docs/`. Confirmá que ambos aparezcan en el ranking. Repetí la prueba con una planilla XLS y una cotización PNG de prueba. Si el agente sigue leyendo, escribí `estado`. Respondé `cancelar` si queda una orden pendiente.
5. Para investigar un error de descarga, mirá `journalctl -u deal-hunter-team -n 100 --no-pager` en `deal-hunter-mdp`. La descarga de adjuntos registra el código HTTP cuando Agentverse lo devuelve.
6. Si cambió `fetch-agent/agentverse_readme.md`, reconectá el mailbox en el inspector de Luxor para que Agentverse publique el README nuevo. Si el sandbox no usa mailbox, pegalo a mano.

### Adjuntos en ASI:One

Cada cotización se adjunta como un archivo. El agente admite de dos a cinco por comparación: PDF, XLS, XLSX, CSV y PNG. Lee las páginas y las hojas dentro de un límite de 10 MB por archivo y 80.000 caracteres de texto en total. El texto extraído se interpreta con `OPENAI_API_KEY`. Los PNG y los PDF escaneados usan OCR con `LLAMA_CLOUD_API_KEY`.

Las listas con precios unitarios y sin cantidades se comparan por artículo con IVA. Para preparar una orden se necesitan cotizaciones con cantidades. El perfil público anuncia PDF, Excel, CSV y PNG. Si el sandbox no usa mailbox, hay que pegar a mano el README de `fetch-agent/agentverse_readme.md` en Agentverse.

## Volver atrás

- **Vercel:** promover el deploy anterior desde el panel.
- **Luxor:** revertir el commit en `main`; la Action publica la versión previa.
