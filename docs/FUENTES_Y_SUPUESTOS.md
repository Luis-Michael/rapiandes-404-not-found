# Fuentes y supuestos verificables

Los materiales originales del curso permanecen sin cambios. `evidencias/inventario.json` registra SHA-256 para detectar modificaciones.

## Datos geográficos

- Grafo y restaurantes: paquete del curso Equipo_2_RapiAndes. Las fichas declaran Geoportal de Quito, catastro turístico, revisión 01/12/2026. Son una muestra de 120 restaurantes, no un directorio comercial vigente.
- Cobertura adicional: `https://nominatim.openstreetmap.org/search`, consultas “Mariscal Sucre, Quito, Ecuador”, “Iñaquito, Quito, Ecuador”, “Belisario Quevedo, Quito, Ecuador” y “Rumipamba, Quito, Ecuador”, con polygon_geojson=1. Polígonos guardados el 09/12/2026. Fuente OpenStreetMap contributors, licencia ODbL: https://www.openstreetmap.org/copyright. La cobertura usa límites de OSM; no se afirma que estos sean la delimitación municipal oficial.
- Direcciones de demostración: generadas por `preparar_demo.py` al encontrar nodos incidentes a las dos calles solicitadas. La esquina representativa usa el ID menor cuando hay carriles separados. Orellana/12 de Octubre usa el acceso de Orellana a Plaza Abraham Lincoln a aproximadamente 16,3 m del nodo de 12 de Octubre; se marca aproximado. No equivale al portal de un cliente.
- Plaza Foch: esquina Mariscal Foch/Reina Victoria del grafo vehicular, no circulación por el interior peatonal de la plaza.
- Se valida cobertura por coordenadas. No se deduce de una etiqueta ingresada por el usuario ni de estar dentro del rectángulo del grafo.

## Supuestos explícitos del escenario completado

La imagen RA-2041 dice 15/12/2026 12:40, caliente y preparación 12 min. Se interpreta lista a las 12:52; saliendo 12:45 quedan 7 min. Si el docente interpreta la preparación desde otra hora, editar `listo_min` y recalcular.

Para los otros pedidos, datos NO especificados por el enunciado: RA-2042 y RA-2044 calientes; RA-2045 fría; todos listos a la salida. RA-2043 es helada según el enunciado. Compartimentos separados confirmados. Son datos de demostración editables, no resultados de OCR ni del RAG. El chat no debe asumirlos sin que el usuario los confirme.

Los tiempos incorporan 3 min en cada parada; el reloj del alimento empieza al completar la recogida y termina al completar la entrega. La espera antes de recoger no consume la vida del alimento pero sí el tiempo del recorrido y de otros pedidos ya cargados.

Modelo de planificación, no servicio comercial: acceso final al edificio, peso, teléfono real, alcohol, edad y equipamiento no se verifican. No afirmar que estos pedidos quedan aceptados para operación real. El teléfono de la comanda es ficticio. Los documentos originales conservan esas reglas y el agente de normativa puede explicarlas.

## Reproducción

Las rutas dependen de las coordenadas elegidas, sentidos de calles, modelo de servicio, preparación y tráfico promedio. Cambiar cualquiera puede cambiar el orden óptimo. Las métricas de cómputo varían entre equipos. Las respuestas de Gemini pueden variar incluso con temperatura 0.
