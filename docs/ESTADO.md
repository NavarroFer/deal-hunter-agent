# Estado al 2026-12-12

Actualizá este archivo cuando cambie algo de acá.

## Hecho

- Comparación, puntaje, confirmación y envío por Resend, con tests.
- Función de feedback (`feedback:` en el chat, o `demo.py`).
- Web publicada con `/probar` para PDF, Excel, CSV y texto.
- API del agente publicada en Vercel.
- Presupuestos en texto libre y PDF en la versión publicada, leídos con OpenAI (`gpt-4o-mini`). Probado con texto y con dos PDF inventados.
- Deploy automático a Luxor al mergear a `main` (primera corrida en verde; falta verificar la respuesta del chat desde ASI:One).
- El perfil de Agentverse sale del código: nombre **Deal Hunter**, @**deal-hunter**, descripción y README de usuarios (`fetch-agent/agentverse_readme.md`). Se publican al hacer Connect → Mailbox en el inspector. Si el mailbox ya estaba conectado, hay que conectarlo de nuevo para que Agentverse reciba el texto nuevo.

## En la rama de integración

- `/probar` conecta el ranking de ejemplo y el análisis en vivo al agente mediante el proxy de Next.js.
- **Llamar a la API** usa las claves del backend para convertir los PDF con LlamaParse y extraer sus cotizaciones con OpenAI. La vista muestra precios unitarios por artículo.
- Para probar esta rama, usá el agente local con `AGENT_API_URL`. La sección siguiente describe la versión publicada de `main`.

## Qué no funciona todavía

- **Aviso de totales:** en una prueba con dos PDF, ambos salieron con «el total no coincide con la suma de los ítems», aunque al menos uno sumaba bien.
- **Imágenes y PDF escaneados:** no hay OCR.
- **Excel viejo (`.xls`):** no se acepta.

## Límites a tener en cuenta

- **El estado vive en memoria.** Órdenes pendientes y límites de envío se pierden al reiniciar. En Vercel puede haber varias instancias, así que un `confirmo` podría caer en una que no tiene la orden y responder «No hay ninguna orden pendiente». Esto sale de leer el código; no está reproducido.
- **PDF largos:** cada archivo se corta en 6.000 caracteres y al modelo llegan 12.000.
- **Posible conteo doble:** un archivo con un título como «Presupuesto N° 1» podría contarse como dos presupuestos (`split_message`). Visto en el código, sin probar.
- **La portada es ilustrativa:** el dashboard y su botón «Confirmar orden» no envían nada.

## Pendiente

- [ ] Conseguir la URL pública del agente en ASI:One y cargarla como `NEXT_PUBLIC_AGENT_URL`.
- [ ] Documentar o automatizar el armado del sandbox de Luxor.
- [ ] Escribir `DESIGN.md` y cerrar la revisión de diseño de la landing (`landing/.impeccable/surfaces/app-page-tsx.md`).

## Decisiones tomadas

- La landing usa un solo tema, **Panel**. Los otros tres se borraron (están en el commit `2efa887`).
- El agente público no escribe a direcciones arbitrarias.
- No se inventan clientes, testimonios, métricas ni precios en la web.
