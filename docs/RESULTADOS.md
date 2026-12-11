# Resultados de validación

## Escenario de cinco pedidos

Resultados reproducidos con el grafo entregado, las coordenadas del catálogo y los supuestos de `datos_adicionales/escenario_demo.json`. El nuevo mapa utiliza las mismas distancias de la versión inicial.

| Medida | Exacto con poda | Vecino más cercano por pares |
|---|---:|---:|
| Distancia | 10,711 km | 20,579 km |
| Tiempo de operación | 65,296 min | 92,208 min |
| Pago estimado | USD 12,69 | USD 16,66 |

El exacto reduce 9,867 km (47,95 %) frente a la heurística en este escenario. Minimiza la distancia; el pago se calcula después a partir de las entregas, los kilómetros con carga y los bonos.

El orden exacto es **R1 → E1 → R5 → R2 → E5 → R4 → R3 → E2 → E3 → E4**. R es recogida y E es entrega. RA-2043, que es el postre helado, tarda 13,25 min desde el fin de la recogida hasta el fin de la entrega. Su límite es de 20 min. Los tiempos de cálculo dependen del equipo. Las repeticiones anteriores están en `evidencias/comparacion_rutas.json`.

## Suite local

Las 34 pruebas pasaron con Python 3.13 en Windows, incluidas las 17 iniciales. Las regresiones nuevas cubren la navegación con estado, el cambio de clave, la comanda validada, la diferencia entre algoritmos, escapes del mapa, el registro concurrente, el historial y el rechazo sin autorización. Gemini se sustituye por un modelo simulado en la suite; LangChain, Chroma local, Folium y el grafo se ejecutan con sus implementaciones reales en las pruebas correspondientes.

Se inspeccionó una copia del índice persistente anterior. Las dos colecciones estaban vigentes, con 19 y 120 documentos respectivamente. Esta comprobación no utilizó Gemini.

El resumen de ruta utilizado por la herramienta ocupa menos del 40 % de la representación JSON compacta completa del escenario, medido en caracteres. Esta comparación no equivale a una medición de tokens ni de consumo en producción.

## Recuperación y tokens · evidencias históricas

En las cuatro preguntas de la prueba de normativa, k=2 y k=4 recuperaron la sección esperada. Se mantuvo k=4 para disponer de condiciones relacionadas. La búsqueda «la marisquería de la Amazonas» produjo candidatos que no justificaban identificar un restaurante único. Mc Donald’s devolvió tres sucursales tras combinar la recuperación semántica y la normalización de nombres.

La evidencia histórica de Gemini count_tokens indica 12.626 tokens para todas las fichas, 3.136.046 para el GraphML y 224 para cuatro fragmentos de una pregunta. Son entradas distintas. Los experimentos actuales de Gemini solo envían fragmentos y el resumen de ruta para contar tokens.

## Integración con Gemini

`evidencias/flujo_completo.json` documenta una ejecución anterior del proyecto con Gemini y la arquitectura anterior de registro. Registró 14 llamadas, 49.336 tokens de entrada y 2.085 de salida. Con las tarifas orientativas del proyecto equivalía a USD 0,0057676 sin indexación. Las cifras son históricas. Los verificadores actuales guardan sus resultados por separado en `salidas/verificaciones/`.

Está pendiente ejecutar la versión remodelada con Gemini real, incluida la lectura de RA-2041, la calidad de las citas y de la búsqueda semántica, el flujo multiherramienta y la comparación del consumo. Los comandos están en el README y deben usarse cuando se autorice cuota.
