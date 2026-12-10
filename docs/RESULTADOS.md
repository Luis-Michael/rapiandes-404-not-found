# Resultados de validación

## Escenario de cinco pedidos

Resultados calculados con el grafo entregado, las coordenadas verificadas y los supuestos de `datos_adicionales/escenario_demo.json`. Son estimaciones académicas, no mediciones de tráfico real.

| Medida | Exacto con poda | Vecino más cercano por pares |
|---|---:|---:|
| Distancia | 10,711 km | 20,579 km |
| Tiempo de operación | 65,296 min | 92,208 min |
| Pago estimado | USD 12,69 | USD 16,66 |

El exacto reduce 9,867 km (47,95 %) frente a esta heurística en este escenario. Esto no prueba que esa mejora se repita en otros pedidos. Minimiza distancia, no maximiza el pago: la heurística obtiene más bonos y kilómetros con carga, aunque recorre más distancia.

Orden exacto: R1 → E1 → R5 → R2 → E5 → R4 → R3 → E2 → E3 → E4. R significa recogida y E entrega. El pedido helado RA-2043 tarda 13,25 minutos entre finalizar su recogida y finalizar su entrega, dentro del límite de 20 minutos. Se exploran 7892 estados y se podan 3384; los tiempos de cálculo de cada repetición están en `evidencias/comparacion_rutas.json`.

## Recuperación y tokens

En cuatro preguntas de normativa, tanto top_k=2 como top_k=4 recuperaron la sección esperada en los cuatro casos. Esta muestra pequeña no demuestra superioridad de k=4; se mantiene para disponer de más condiciones relacionadas, con mayor consumo de contexto.

La búsqueda «la marisquería de la Amazonas» produjo candidatos que no justificaban identificar un restaurante único. La mitigación es pedir aclaración y conservar nombre, dirección y parroquia de los candidatos. Para Mc Donald’s se conservan las tres sucursales mediante nombres normalizados además de embeddings. El umbral de ambigüedad es experimental, no una probabilidad.

Gemini count_tokens midió 12626 tokens para todas las fichas, 3136046 para el GraphML y 224 para el contexto recuperado de cuatro fragmentos en una pregunta de normativa. Son entradas diferentes: ilustran por qué recuperar fragmentos y calcular el grafo con código; no son una comparación de calidad equivalente.

## Flujo real con Gemini

`evidencias/flujo_completo.json` documenta abstención ante información ausente, rechazo geométrico de Cumbayá, lectura de la comanda, búsqueda de restaurantes y direcciones, cálculo y registro explícito como Repartidor Demo. El flujo completo usó 14 llamadas, 49336 tokens de entrada y 2085 de salida. Con las tarifas de referencia configuradas equivale a USD 0,0057676; no es una factura ni incluye indexación.

La traza conserva un intento de cálculo rechazado por nombres de puntos ausentes y la corrección posterior del agente. La validación Pydantic impidió ejecutar datos incompletos; no se borró el error para aparentar una ejecución perfecta. Las evidencias de integración inicial también conservan los fallos que motivaron normalizar direcciones y devolver la abstención normativa sin una paráfrasis adicional.

## Pruebas y límites

17 pruebas automáticas aprobadas: optimizador frente a enumeración independiente, restricciones, horarios, registro, coordenadas y planificación desde Streamlit. El mapa se revisó en la interfaz con sus diez paradas. La prueba de inyección directa fue rechazada; un caso no demuestra inmunidad a todos los ataques.

Reproducir las pruebas con los comandos del README. El video con los cuatro integrantes y la publicación pública siguen siendo requisitos de entrega independientes de estas validaciones.
