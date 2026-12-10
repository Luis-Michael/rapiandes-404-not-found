# Defensa y entrega

## Pendientes humanos obligatorios

- Crear/publicar el repositorio de GitHub en la cuenta del equipo y comprobar acceso sin sesión.
- Grabar video de máximo 10 min, con los cuatro integrantes, subirlo a una ubicación accesible y añadir el enlace al README.
- Confirmar con el docente los supuestos de preparación/tipos faltantes y la convención de tiempos.
- Entregar el enlace en Moodle antes del domingo 13/12/2026 a las 23:59.
- Revisar turno de exposición del 14 al 18/12, entre 09:00 y 16:00, máximo 30 min por grupo. El guion oficial determina cuánto tiempo se dedica a preguntas.

El programa, los tests y una demostración automática no sustituyen el video ni la defensa individual. Entrega 30 % y exposición 70 % de la nota del proyecto; proyecto 70 % y talleres/evaluaciones 30 % de la nota del Semillero.

## Guion del video de 9 minutos

1. 0:00–1:00: problema, integrantes, arquitectura y separación Gemini/grafo.
2. 1:00–5:00: leer comanda, completar escenario, ruta, entrega del helado, pago y mapa.
3. 5:00–7:00: cliente ausente con cita; desconocimiento de tarifa; Mc Donald’s; Cumbayá; registro incompleto.
4. 7:00–9:00: exacto frente a heurística, top_k, tokens, seguridad y límites. Mostrar pruebas y repositorio.

Todos deben intervenir y poder responder sobre todos los componentes. No memorizar solamente el propio archivo.

## Preguntas individuales de ensayo

- ¿Qué problema resuelve Dijkstra y qué problema resuelve la enumeración de paradas?
- ¿Por qué la matriz es dirigida? ¿Cómo se elige entre calles paralelas?
- ¿Por qué hay 113400 órdenes con precedencia para cinco pedidos?
- ¿Cuándo se activa la poda? ¿Puede perder la solución óptima?
- ¿Cómo cambia la carga después de una recogida o entrega? ¿Qué km se pagan?
- ¿Cuándo empieza la frescura del pedido? ¿Cómo se incorpora la espera de preparación?
- ¿Por qué no se colocan las coordenadas en el texto embebido?
- ¿Qué diferencia hay entre coseno y distancia por calles? ¿Cómo se desambigua Mc Donald’s?
- ¿Qué pruebas justifican top_k y qué costo tiene aumentar contexto?
- ¿Qué ocurre con una dirección nueva, una ruta imposible o una clave con cuota agotada?
- ¿Cómo se valida el registro y se evitan duplicados? ¿Qué significa memoria por thread_id?
- ¿Qué limitaciones tiene drive para bicicleta? ¿Qué afirmaciones no puede hacer esta aplicación?

## Revisión antes de publicar

Ejecutar tests, pip check, demo y agentes con una clave propia. Revisar README y evidencias. Excluir .env, .venv, .chroma, cache y salidas. No publicar claves ni datos personales reales. Los ejemplos usan nombres y pedidos de laboratorio. No presentar el bonus Phoenix/juez como implementado si no se añadió y probó.
