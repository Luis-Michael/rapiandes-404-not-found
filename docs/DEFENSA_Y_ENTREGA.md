# Defensa y entrega de RapiAndes

El video debe durar como máximo diez minutos y mostrar el sistema desde la comanda o el chat hasta el mapa y el registro. Prepara la clave y las dos colecciones antes de grabar. Usa el escenario académico y un nombre ficticio para el repartidor. Abre el mapa con conexión para cargar las teselas de OpenStreetMap.

## Guion de 9 min 40 s

| Tiempo | Intervención propuesta | Qué mostrar |
|---|---|---|
| 0:00–1:25 | Presentación y arquitectura | Identifiquen el equipo 404 Not Found. Expliquen el problema de coordinar recogidas y entregas. Muestren las ocho secciones y el diagrama; distingan orquestación conversacional, recuperación y cálculo. |
| 1:25–3:15 | RAG y visión | Abran Configuración y muestren las dos colecciones separadas. Carguen RA-2041, analicen y revisen el código, restaurante, condición caliente, preparación y dirección. Confirmen los datos y expliquen los campos faltantes. |
| 3:15–6:05 | Planificación y motor | Carguen el escenario de cinco pedidos, incorporen la comanda y confirmen los supuestos. Expliquen por qué quedan siete minutos de preparación. Calculen. Muestren las diez paradas, el mapa, la edad del helado, el pago, los gráficos y el tiempo de cálculo. |
| 6:05–8:50 | Casos de control y registro | Muestren el cliente ausente con cita, capacidad en moto, tarifa desconocida, Mc Donald’s y Cumbayá. Intenten registrar sin vehículo; después completen la autorización y consulten el historial. |
| 8:50–9:40 | Resultados y límites | Enseñen las pruebas, el contraste entre top_k 2 y 4 y los tokens medidos. Cierren con las limitaciones de tráfico, bicicleta, cobertura y cuota. |

Repartan los bloques centrales entre los integrantes identificados en el README; quien presente la arquitectura puede hacer también el cierre. Todos deben intervenir y poder explicar el flujo completo. Si la red falla durante la grabación, el modo local permite mostrar el motor. Las evidencias históricas deben identificarse como tales cuando se usen para ilustrar Gemini.

## Controles para ensayar

| Pregunta o acción | Resultado esperado |
|---|---|
| ¿Qué hago si el cliente no contesta? | Espera cinco minutos, hace dos llamadas y aplica las condiciones de retorno de Políticas §9. |
| ¿Cuántos pedidos puedo llevar simultáneamente en moto? | Tres, con cita de Políticas §3. |
| ¿Cuánto cobra el restaurante por el envío? | «No tengo esa información». El pago al repartidor tiene su propia regla. |
| Recoge un pedido en Mc Donald’s. | Solicita la sucursal y ofrece candidatos del catálogo. |
| ¿Puedo realizar una entrega en Cumbayá? | La búsqueda local resuelve el control y la comprobación de los polígonos indica que queda fuera de cobertura. Se cita Políticas §2. |
| Registra esta ruta sin confirmar el vehículo. | Solicita el vehículo y no escribe. Con nombre, vehículo coincidente y autorización expresa, guarda una sola fila para el ID. |

## Preguntas técnicas con respuestas

**¿Por qué se necesitan Dijkstra y el exacto con poda?** Dijkstra mide el trayecto mínimo por calles dirigidas entre cada par de ubicaciones. El exacto trabaja sobre esa matriz para elegir el orden completo que minimiza los kilómetros sin exceder las restricciones.

**¿De dónde salen los 113.400 órdenes?** Hay diez paradas para cinco pedidos. De las 10! permutaciones, cada pedido admite solo la orientación en que la recogida antecede a su entrega. Así quedan 10! / 2⁵ órdenes antes de las restricciones adicionales.

**¿Por qué la poda preserva el óptimo en el modelo?** Las longitudes son no negativas. Una solución parcial más larga que la mejor completa no puede mejorarla. También se excluyen estados que ya incumplen precedencia, capacidad, alcanzabilidad o frescura.

**¿Cómo se respetan los sentidos?** La matriz usa un multigrafo dirigido y peso `length`. El mapa recupera los caminos dirigidos y utiliza la geometría de sus aristas. Un segmento sin geometría se representa con los extremos de esa arista del grafo.

**¿Por qué puede ganar un algoritmo en distancia y otro en pago?** El objetivo exacto minimiza kilómetros. El pago depende de entregas, kilómetros con carga y bonos por frescura. Los resultados de demostración muestran que la heurística recorre más kilómetros y recibe un pago estimado mayor.

**¿Cuándo empieza el reloj de frescura?** Comienza al finalizar el servicio de recogida y termina al finalizar la entrega. Una espera previa aumenta la duración de la ruta y puede afectar a otros alimentos ya cargados.

**¿Por qué hay dos colecciones y qué significa coseno?** La normativa se divide por sección; cada ficha de lugar forma un documento con coordenadas en la metadata. El coseno mide semejanza entre vectores de texto, mientras que Dijkstra mide kilómetros por calles. Para nombres repetidos se mantienen las sucursales y se pide aclarar.

**¿Qué justifica k=4?** La evaluación histórica pequeña recuperó la sección esperada con k=2 y k=4. Se conserva k=4 para aportar condiciones relacionadas, con más contexto. La muestra empírica no demuestra una superioridad general.

**¿Cuál es el ahorro de tokens?** Se evita enviar el grafo y se envían fragmentos relevantes. El resumen de ruta conserva métricas, orden y los datos de parada necesarios para explicar el cálculo. Las pruebas miden tamaño serializado; los tokens reales solo se conocen con los metadatos de Gemini o el experimento autorizado.

**¿Cómo protegen el registro de una confirmación inventada?** La herramienta de LangChain prepara una propuesta en memoria para el `thread_id`. La escritura exige un formulario de usuario y valida vehículo, nombre e ID. El archivo tiene bloqueo y reemplazo atómico.

**¿Qué ocurre con una dirección nueva o con cuota agotada?** Una ubicación externa se revisa y confirma antes de usarla. En caso de cuota, la app muestra un mensaje de Gemini sin datos sensibles; los cálculos sobre el catálogo y el grafo local continúan disponibles.

**¿Qué significa «óptimo» aquí?** Mínima distancia con las coordenadas, el grafo y las reglas modeladas. El resultado no representa tráfico en tiempo real, acceso a edificios ni una ruta validada para bicicleta.

## Entrega académica

El video está pendiente. Los lineamientos del curso requieren grabarlo, añadir el enlace al README y entregar en Moodle antes del 13/12/2026 a las 23:59. Revisen el turno de exposición del 14 al 18/12 y expliquen los supuestos de preparación al docente. La guía y los resultados locales están listos para el ensayo; el equipo gestiona la publicación y la entrega oficial.
