# Estado al 2026-12-19

Actualizá este archivo cuando cambie algo de acá.

## Hecho

- La web carga el contador de Merry Shipmas en español e inglés. Después del merge, abrí producción en incógnito y verificá «Connected · live» en `/ms/build`.

- Comparación, puntaje, confirmación y envío por Resend, con tests.
- Función de feedback (`feedback:` en el chat, o `demo.py`).
- `/probar` abre un chat guiado: pregunta qué comprás, pide los presupuestos de a uno y, si no hay, arma tres de prueba. Tus mensajes van en negro y los del agente en durazno. Arriba hay tres pasos numerados: el actual va en naranja. También acepta PDF, Excel, PNG, CSV y texto. Un botón descarga `presupuestos-de-ejemplo.zip` (3 CSV y 2 PDF de `docs/`) para probar la carga. El zip es una copia: si cambian esos archivos, hay que rearmarlo.
- Cuando el mail está autorizado, el botón de `/probar` dice «Confirmar y enviar la orden»; si no, «Descargar PDF de la orden», que además lo descarga solo. La tarjeta del proveedor ganador tiene el mismo botón.
- API del agente publicada en Vercel.
- La portada abre con el problema animado: el precio unitario más bajo del ejemplo termina siendo el total más caro, por el IVA. El tablero quedó en la sección siguiente.
- `/probar` usa el mismo diseño que la portada: una tarjeta por proveedor, sello si cotizó sin IVA, barras de puntaje y animaciones.
- La portada termina con una banda que enlaza al chat de ASI:One (`@deal-hunter-mdp`) y al código. El botón secundario del encabezado y del cierre también abre ASI:One.
- Presupuestos en texto libre y PDF en la versión publicada, leídos con OpenAI (`gpt-4o-mini`). Probado con texto y con dos PDF inventados.
- Deploy automático a Luxor al mergear a `main`. Desde el 2026-12-12 a las 16:27 UTC la variable `LUXOR_SESSION_ID` apunta a `deal-hunter-mdp`. El sandbox anterior, `deal-hunter-agent`, quedó en pausa hasta el 2026-12-19. La comparación llega al agente de chat. Un «confirmo» dirigido a ASI:One, y no al agente, no llega: ver límites.
- El chat deja en el log cómo terminó cada pedido: `Request finished status=sent` (o `send_failed`, `nothing_pending`, etc.). Si el envío falla, agrega `http=403` o `error=TimeoutError`. No escribe direcciones, claves, el remitente ni el cuerpo de Resend.
- El perfil de Agentverse sale del código: nombre **deal-hunter**, @**deal-hunter**, descripción y README de usuarios (`fetch-agent/agentverse_readme.md`). Se publican al hacer Connect → Mailbox en el inspector. Si el mailbox ya estaba conectado, hay que conectarlo de nuevo para que Agentverse reciba el texto nuevo. Un `AGENT_NAME` viejo (`Deal Hunter` o `shipmas-specialist`) no pisa ese nombre. Cada respuesta del chat de ASI:One abre con `### deal-hunter`.
- El listing del team `@deal-hunter-mdp` tiene 10 keywords en inglés en Insights: compare quotes, compare supplier quotes, deal hunter, excel quotes, pdf quotes, price comparison, procurement, purchase order, quote comparison, supplier quotes.
- El mail de la orden y el PDF adjunto usan la estética de la landing: fondo gris, encabezado naranja, tarjeta blanca y el total sobre durazno.
- Al confirmar, el agente entrega el PDF de la orden en el chat y en la respuesta de la API. El mail sigue saliendo solo a destinatarios autorizados. Si no lo están, igual queda el PDF y la orden se cierra.
- Si ya hay una orden pendiente y el mensaje no trae presupuestos nuevos, el agente repite el ganador y vuelve a pedir «confirmo» o «cancelar». La orden no se borra.
- Los archivos y los links de un mismo pedido se leen a la vez. La cotización de moneda se guarda 10 minutos y, si hay más de una, se piden juntas. Si el turno ya no tiene un segundo, no se llama al modelo.
- Si escribís «hola» o mandás un solo presupuesto, el chat pregunta de a uno: qué necesitás, si tenés cotizaciones o querés tres de prueba, y después cada presupuesto. Con 2 ya compara. Los de prueba usan proveedores inventados y lo dicen en el ranking. El ejemplo de una línea sigue funcionando en el primer mensaje. Lo juntado se guarda en memoria 30 minutos, igual que la orden pendiente. Si recargás `/probar` a mitad del chat, el agente repite la pregunta en vez de decir que no entendió.

- Si el presupuesto dice que sus precios son con o sin IVA, lo decide el código leyendo el documento, no el modelo. Antes, con los cinco de ejemplo, ganaba Papelera Sur con su total sin IVA.
- Login opcional con Google en `/probar`, publicado el 2026-12-14. Se compara igual sin cuenta.
- Con sesión, cada comparación de la web se guarda en el historial (`/historial`): proveedores y cómo cambian sus condiciones. La demo y el chat de ASI:One no se guardan. Requiere correr el SQL (ver [DESPLIEGUE.md](DESPLIEGUE.md)).
- El chat de ASI:One lee PDF (también escaneado), Excel `.xls` y `.xlsx`, CSV y PNG. `/probar` acepta los mismos formatos: el `.xlsx` se pasa a texto en el navegador; el PNG y el `.xls` van al agente.

## Comparación en vivo

Ya está en `main`; falta probarla en la versión publicada.

- `/probar` conecta el ranking de ejemplo y el análisis en vivo al agente mediante el proxy de Next.js.
- La demo y la comparación con archivos comparten la fórmula de puntaje. En `/probar` podés mantener el ranking equilibrado, priorizar el precio final o la entrega, o personalizar el peso de cada criterio. El ranking indica los puntos que aplica y mantiene las verificaciones de elegibilidad.
- En el chat podés incluir «No tengo apuro, priorizá el precio» o «Priorizá la entrega» al pedir la comparación. En la web podés abrir **Prioridad de compra** cuando el chat pregunta por los presupuestos y **Cambiar prioridad del ranking** después de ver quién conviene. Sirve para presupuestos propios y de prueba, sin volver a leer los archivos mientras la sesión del agente siga disponible.
- **Comparar presupuestos** usa las claves del backend para convertir los PDF con LlamaParse y extraer sus cotizaciones con OpenAI. La vista muestra precios unitarios por artículo.

## Qué no funciona todavía

- **Aviso de totales:** en una prueba con dos PDF, ambos salieron con «el total no coincide con la suma de los ítems», aunque al menos uno sumaba bien.
- **Fotos JPG:** no se aceptan. El chat y `/probar` leen PNG.

## Límites a tener en cuenta

- **El estado vive en memoria.** Órdenes pendientes, el chat guiado y los límites de envío se pierden al reiniciar. En Vercel puede haber varias instancias, así que un `confirmo` o el segundo presupuesto podrían caer en una que no tiene el estado. Esto sale de leer el código; no está reproducido.
- **«To: ASI:One» no es el agente.** ASI:One puede contestar sin pasarle el mensaje. En ese caso no hay mail y el log no tiene `Handling inbound text`. Para enviar hay que escribirle al agente, por «Chat with Agent» o el @handle. El 2026-12-12, a las 16:55:47 UTC, el log registró `Handling inbound text (515 chars)` y nada más. El «confirmo» de las 16:58 UTC no dejó línea. El proceso era el mismo desde las 16:36:33 UTC y no había otro `agent.py` en el sandbox. La frase que mostró el chat no está en este código.
- **Catálogos adjuntos en ASI:One.** Hasta 10 MB por PDF y 80.000 caracteres de texto extraído por comparación, incluido el mensaje. Una lista mayorista de unas 13 páginas con tablas puede superar ese tope. Los documentos enviados mediante enlaces HTTPS usan el lector anterior.
- **Posible conteo doble:** un archivo con un título como «Presupuesto N° 1» podría contarse como dos presupuestos (`split_message`). Visto en el código, sin probar.
- **La portada es ilustrativa:** el dashboard y su botón «Confirmar orden» no envían nada.

## Pendiente

- [ ] **Comparar catálogos completos de proveedores de almacén en ASI:One.** Leer cada PDF por bloques, reunir los artículos por proveedor y comparar productos equivalentes por precio unitario con IVA. La prueba de aceptación es adjuntar dos listas de unas 13 páginas en un solo mensaje, aunque superen el límite actual de texto, y comprobar que el resultado incluya productos de la última página de ambas listas.
- [ ] **Guardar las órdenes pendientes en Supabase**, para que un `confirmo` no se pierda entre reinicios o instancias. El proyecto ya existe (`deal hunter db`). Al 2026-12-14 la conexión responde y el esquema `public` no tiene tablas, vistas ni funciones. El código todavía no lo usa. Para arrancar:
  - Pedir acceso al proyecto y poner `SUPABASE_URL` y `SUPABASE_SECRET_KEY` en `fetch-agent/.env`. La clave va solo en el servidor: nunca en el repo ni en una variable `NEXT_PUBLIC_`.
  - Propuesta, a confirmar: una tabla con remitente, orden y vencimiento a los 30 minutos, con RLS activado y sin políticas. El cambio va en `fetch-agent/deal_hunter.py` (`_pending`), y sin las variables tiene que seguir funcionando en memoria.
  - Cargar las dos variables en Vercel y en el sandbox de Luxor antes de mergear el código.
  - Los límites de envío (`_sent`) también viven en memoria; pueden ir en un segundo paso.
- [x] Los botones de la portada abren el chat de ASI:One de `@deal-hunter-mdp` aunque no esté cargada `NEXT_PUBLIC_AGENT_URL`.
- [ ] Republicar el README y la descripción en Agentverse. El sandbox del team no usa mailbox: el texto nuevo de `agentverse_readme.md` no llega solo al perfil público.
- [ ] Documentar o automatizar el armado del sandbox de Luxor.
- [ ] Escribir `DESIGN.md` y cerrar la revisión de diseño de la landing (`landing/.impeccable/surfaces/app-page-tsx.md`).

## Decisiones tomadas

- La landing usa un solo tema, **Panel**. Los otros tres se borraron (están en el commit `2efa887`).
- El agente público no escribe a direcciones arbitrarias.
- No se inventan clientes, testimonios, métricas ni precios en la web.
