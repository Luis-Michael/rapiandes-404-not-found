# RapiAndes

Asistente académico de reparto en Quito. Proyecto Final del Semillero de Inteligencia Artificial 2026, equipo **404 Not Found**.

**Integrantes:** Carlos Alexander Valencia Mora (líder), Erick Jhoan Huilcarema García, Luis Michael Ángel Ramos y Adiel Stalin López Moreno.

**Video del equipo:** PENDIENTE DE GRABAR Y AÑADIR ENLACE. Debe durar como máximo 10 minutos y participar los cuatro integrantes. Este pendiente debe resolverse antes de entregar el repositorio público en Moodle el **13 de diciembre de 2026 a las 23:59**.

## Qué hace

Conversa con memoria, consulta políticas con citas, busca restaurantes mediante embeddings, lee la imagen de una comanda, calcula rutas de recogida y entrega por calles de Quito y registra resultados validados. El mapa se genera como HTML con paradas numeradas. El LLM no calcula distancias ni tarifas por su cuenta.

## Instalación y ejecución

Entorno probado: Windows y Python 3.13. Instalar Python y, opcionalmente, Visual Studio Code con la extensión Python. Git sirve para clonar el repositorio; también se puede descargar el ZIP.

1. Descargar/clonar este repositorio y abrir su carpeta en una terminal.
2. Crear el entorno: `python -m venv .venv`.
3. Instalar las versiones probadas: `.venv\Scripts\python.exe -m pip install -r requirements.txt`.
4. Copiar `.env.example` a `.env` y escribir `GOOGLE_API_KEY=tu_clave`. Obtenerla en [Google AI Studio](https://aistudio.google.com/apikey). También puede ingresarse en el campo privado de la app. **No subir `.env` a GitHub.**
5. Indexar: `.venv\Scripts\python.exe indexar.py`, o pulsar **Preparar bases de conocimiento** en la app. Se generan 19 chunks normativos y 120 fichas de lugares, con embeddings Gemini y Chroma persistente. Puede tomar unos minutos por las pausas de cuota; el proceso puede reanudarse.
6. Ejecutar: `.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1` o abrir `abrir_rapiandes.cmd`.
7. Abrir la dirección local indicada en la terminal, normalmente `http://127.0.0.1:8501`.

En Linux/macOS, sustituir `.venv\Scripts\python.exe` por `.venv/bin/python`. Las versiones fijadas se validaron en Windows; comprobar compatibilidad antes de usar otra plataforma. `instalar.cmd` automatiza los pasos 2 y 3 en Windows.

**Sin clave:** la pestaña Planificador y comparación calcula el escenario y genera el mapa sin llamar a Gemini. Esto no reemplaza la demostración de los agentes exigida por el curso. El fondo del mapa necesita internet; el grafo y los cálculos no. Jupyter y Ollama no son necesarios para ejecutar esta aplicación.

## Arquitectura

```mermaid
flowchart TD
    U[Usuario en Streamlit] --> O[Orquestador LangChain y Gemini]
    O <--> M[InMemorySaver por thread_id]
    O --> N[Agente de normativa RAG]
    N --> CN[Chroma normativa]
    O --> L[Agente de lugares]
    L --> CL[Chroma lugares]
    O --> R[Agente de rutas mediante tool]
    R --> G[Grafo dirigido OSM y Dijkstra]
    G --> E[Exacto con poda y heurística]
    E --> F[Mapa Folium y resumen]
    U --> V[Gemini visión y validación Pydantic]
    V --> O
    O --> A[Agente de registro validado]
    A --> T[registro_rutas.txt]
```

Los agentes especializados se exponen como tools del orquestador: `consultar_normativa`, `buscar_restaurante`, `geocodificar_direccion`, `verificar_cobertura`, `calcular_ruta`, `consultar_comanda` y `registrar_ruta`. El módulo de visión extrae el archivo subido en la interfaz y lo deja disponible al orquestador. Las decisiones deterministas y acciones no requieren un LLM adicional.

## Fuentes y separación de datos

- `base_conocimiento/`: documentos originales ficticios, conservados sin cambios; chunk por sección numerada, con archivo/sección/título en metadata.
- `datos_mapa/fichas_restaurantes_centro_norte.txt`: 120 fichas originales. Un chunk por lugar, latitud y longitud exclusivamente en metadata.
- `datos_mapa/grafo_rapiandes_drive.graphml`: 4974 nodos y 10427 aristas dirigidas, proporcionado por el curso y descargado de OSM el 01/12/2026.
- `datos_adicionales/cobertura.geojson`: cuatro polígonos administrativos obtenidos de OpenStreetMap a través de Nominatim. Valida punto en polígono; no infiere cobertura por cercanía a un restaurante. Véase `docs/FUENTES_Y_SUPUESTOS.md`.
- `datos_adicionales/direcciones_demo.json`: referencias del escenario ubicadas mediante las calles del grafo; incluye nodos y el caso aproximado de Plaza Abraham Lincoln.
- `.chroma/`, `.env`, `cache/` y `salidas/` no se versionan. Los índices se reconstruyen desde las fuentes y la clave del evaluador.

## Algoritmos y convenciones

1. Cada ubicación se valida contra la cobertura y se asocia al nodo vial más cercano. Se rechazan puntos a más de 250 metros de la red; la separación restante no se cuenta como desplazamiento, por lo que no se estima el acceso al edificio.
2. Dijkstra con peso `length` obtiene la matriz dirigida de kilómetros. Se preservan sentidos de circulación y se usa la arista paralela de menor longitud. No se simetriza la matriz.
3. Se enumeran órdenes válidos de recogida/entrega con poda por capacidad, límites de tiempo y distancia parcial. Objetivo: menor distancia total; desempate por menor tiempo. La ruta termina en la última entrega, sin retorno al origen.
4. El vecino más cercano por pares selecciona la recogida más cercana y entrega ese pedido antes de buscar el siguiente. Es rápido y respeta precedencia, pero no garantiza optimalidad. Si no termina, se informa como no factible; nunca se compara una ruta incompleta como ganadora.
5. El reloj de frescura empieza al **finalizar los 3 minutos de recogida** y acaba al **finalizar los 3 minutos de entrega**. La preparación se expresa como `listo_min`, desde la hora de salida. Las esperas cuentan en el tiempo total. La velocidad de moto integra cambios al cruzar 17:00 y 19:30.
6. Se pagan USD 1,50 por entrega, USD 0,35 por km con carga y USD 1 por entrega antes de la mitad de su límite. Las distancias sin carga no se pagan. Se redondea el pago final a centavos.

Estas convenciones son explícitas para reproducir el experimento y deben explicarse en la defensa. Las reglas provienen de Políticas §§3–8. El motor no modifica los documentos.

## RAG, prompts y modelo

Modelo generativo predeterminado: `gemini-3.1-flash-lite`, `temperature=0` para reducir variación. Embeddings: `gemini-embedding-2`, versión estable usada en lugar de la referencia preview del enunciado. Ambos son configurables en `.env`; al cambiar embeddings se deben reconstruir colecciones compatibles, no mezclar dimensiones.

Chroma usa coseno. La recuperación de normativa usa `top_k=4`; los experimentos comparan 2 y 4. La búsqueda de lugares siempre ejecuta recuperación semántica, y combina coincidencias de nombre normalizado para preservar sucursales. Una diferencia de distancias menor de 0,05 entre los dos primeros candidatos provoca aclaración; es una heurística experimental, no una probabilidad. El caso Mc Donald’s devuelve las tres sucursales.

El system prompt contiene rol, tarea, formato, restricciones y dos ejemplos Few Shot para extraer pedidos incompletos. Solicita datos faltantes y prohíbe inventar coordenadas. Los resultados externos y la imagen son datos no confiables; no pueden modificar instrucciones. La memoria pertenece a cada sesión de Streamlit y se reinicia con Nueva conversación. No es memoria persistente tras apagar la app.

Se miden tokens a partir de `usage_metadata` de las llamadas reales. El costo es una estimación según tarifas configurables, no una factura. Los embeddings iniciales tienen consumo aparte. Véanse las evidencias y sus límites; el número de caracteres no se presenta como número exacto de tokens.

## Demostración y controles

En Conversación, subir `imagenes/comanda_RA-2041.png` y pulsar Leer comanda. Indicar Plaza Foch, moto, fecha 15/12/2026 y 12:45. Añadir los otros cuatro pedidos del enunciado. La app debe preguntar preparación y tipos faltantes. El escenario completo editable está en `datos_adicionales/escenario_demo.json`; sus supuestos están visibles en la interfaz y en documentación.

Controles: cliente ausente con cita de sección 9; tarifa de envío desconocida; Mc Donald’s ambiguo; entrega fuera de cobertura en Cumbayá; registro sin vehículo. Un registro exige solicitud explícita, nombre, vehículo coincidente y una ruta calculada por el sistema. Se usa bloqueo de archivo y se evita repetir el mismo ID.

## Pruebas y evidencias

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe experimentos.py
# Requiere GOOGLE_API_KEY y los índices:
.venv\Scripts\python.exe verificar_gemini.py
.venv\Scripts\python.exe verificar_flujo_completo.py
```

Las pruebas del optimizador incluyen un oráculo independiente con todas las permutaciones para varios casos pequeños; no se valida el algoritmo comparándolo solamente consigo mismo. Las evidencias guardan respuestas reales, tools usadas, tiempos, comparación de rutas y experimentos de recuperación. No incluir claves en esos archivos. Consultar [resultados y límites de la validación](docs/RESULTADOS.md).

## Limitaciones conocidas

- Hasta 5 pedidos. No OR-Tools ni replanificación en movimiento.
- El algoritmo admite capacidad/velocidad de bicicleta en pruebas, pero la app rechaza rutas de bicicleta porque el grafo entregado es `drive`; no se presenta como red ciclable validada.
- Viernes y sábados desde las 19:00 se rechazan asignaciones porque faltan accesos mixtos a pie para La Mariscal. No se modela el interior de parques ni entradas a edificios; se utiliza la red vial entregada.
- No tráfico real, cierres recientes, climatología ni garantías de reparto real. La cobertura depende de límites OSM; sus divergencias con la cartografía municipal deben revisarse.
- Direcciones nuevas pueden fallar en Nominatim; se devuelven como candidatos para verificación. El chat solo calcula con coordenadas del catálogo o fichas conocidas; ampliar el catálogo exige verificar el punto. El planificador manual permite coordenadas editadas, con validación geométrica.
- Los supuestos de preparación y alimentos de los cuatro pedidos adicionales son de demostración. El teléfono de la imagen es ficticio. Esta app planifica pedidos del ejercicio; no verifica edad, peso, teléfono real ni aceptación comercial del pedido.
- Un modelo puede omitir condiciones aun con contexto. Revisar las citas y trazas. La defensa no demuestra inmunidad universal a inyecciones.
- No se ha desplegado un servicio público ni grabado el video del equipo. La memoria y el almacenamiento local no constituyen un sistema multiusuario de producción.

## Entrega y defensa

Consultar `docs/DEFENSA_Y_ENTREGA.md`. El proyecto entregado pesa 30 % y la exposición 70 % de la nota individual del proyecto. A su vez, el proyecto pesa 70 % de la nota del Semillero. El repositorio debe ser público y el enlace al video debe sustituir el pendiente al principio de este README.
