# Estado al 2026-12-12

Actualizá este archivo cuando cambie algo de acá.

## Hecho

- Comparación, puntaje, confirmación y envío por Resend, con tests.
- Función de feedback (`feedback:` en el chat, o `demo.py`).
- Web publicada con `/probar` para PDF, Excel, CSV y texto.
- API del agente publicada en Vercel.
- Deploy automático a Luxor al mergear a `main` (primera corrida en verde; falta verificar la respuesta del chat desde ASI:One).

## En la rama de integración

- `/probar` conecta el ranking de ejemplo y el análisis en vivo al agente mediante el proxy de Next.js.
- **Llamar a la API** usa las claves del backend para convertir los PDF con LlamaParse y extraer sus cotizaciones con OpenAI. La vista muestra precios unitarios por artículo.
- Para probar esta rama, usá el agente local con `AGENT_API_URL`. La sección siguiente describe la versión publicada de `main`.

## Qué no funciona todavía

- **Presupuestos en texto libre en la versión publicada.** La API de Vercel no tiene modelo configurado (comprobado: responde «no hay modelo configurado»). Solo entiende campos como `Proveedor: …`, `Ítem: …`, `Entrega: …`. Un PDF real de un proveedor no se lee. Falta cargar `NEBIUS_API_KEY` y `NEBIUS_MODEL_ID` en el proyecto.
- **Imágenes y PDF escaneados:** no hay OCR.
- **Excel viejo (`.xls`):** no se acepta.

## Límites a tener en cuenta

- **El estado vive en memoria.** Órdenes pendientes y límites de envío se pierden al reiniciar. En Vercel puede haber varias instancias, así que un `confirmo` podría caer en una que no tiene la orden y responder «No hay ninguna orden pendiente». Esto sale de leer el código; no está reproducido.
- **PDF largos:** cada archivo se corta en 6.000 caracteres y al modelo llegan 12.000.
- **Posible conteo doble:** un archivo con un título como «Presupuesto N° 1» podría contarse como dos presupuestos (`split_message`). Visto en el código, sin probar.
- **La portada es ilustrativa:** el dashboard y su botón «Confirmar orden» no envían nada.

## Pendiente

- [ ] Configurar el modelo en el agente publicado.
- [ ] Conseguir la URL pública del agente en ASI:One y cargarla como `NEXT_PUBLIC_AGENT_URL`.
- [ ] Documentar o automatizar el armado del sandbox de Luxor.
- [ ] Escribir `DESIGN.md` y cerrar la revisión de diseño de la landing (`landing/.impeccable/surfaces/app-page-tsx.md`).

## Decisiones tomadas

- La landing usa un solo tema, **Panel**. Los otros tres se borraron (están en el commit `2efa887`).
- El agente público no escribe a direcciones arbitrarias.
- No se inventan clientes, testimonios, métricas ni precios en la web.
