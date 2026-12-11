# RapiAndes · Inteligencia logística

RapiAndes es un asistente de reparto para el centro-norte de Quito. Consulta las reglas de una plataforma ficticia, localiza establecimientos, lee comandas y calcula itinerarios de recogida y entrega sobre el grafo vial entregado por el curso.

**Equipo 404 Not Found** · Proyecto final del Semillero de Inteligencia Artificial 2026 de Netlife.

**Integrantes.** Carlos Alexander Valencia Mora (líder), Erick Jhoan Huilcarema García, Luis Michael Ángel Ramos y Adiel Stalin López Moreno.

**Video de entrega.** Pendiente de grabar. El guion de hasta diez minutos, la distribución de intervenciones y las preguntas de defensa están en [Defensa y entrega](docs/DEFENSA_Y_ENTREGA.md).

## Instalación y ejecución en Windows

Usa Python 3.13 y abre PowerShell en la raíz del repositorio. Si el entorno `.venv` ya existe y funciona, reutilízalo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Abre la dirección indicada por Streamlit, habitualmente `http://127.0.0.1:8501`. Los scripts `instalar.cmd` y `abrir_rapiandes.cmd` ofrecen los mismos pasos en Windows.

**Sin Gemini.** Usa **Inicio → Escenario académico** para calcular la demostración. También puedes editar pedidos en el planificador, comparar algoritmos, descargar los resultados y registrar una asignación. Dijkstra y la optimización funcionan con los datos locales. La cartografía de fondo carga teselas de OpenStreetMap por internet.

**Con Gemini.** Ingresa la clave protegida en **Configuración**, o copia `.env.example` a `.env` y completa `GOOGLE_API_KEY`. El archivo `.env` queda fuera de Git. En Configuración, pulsa **Preparar bases de conocimiento** para generar los embeddings faltantes. También puedes ejecutar `indexar.py` con el mismo intérprete. Preparar las bases, enviar consultas, geocodificar direcciones externas y analizar imágenes puede requerir conexión. Las acciones de Gemini consumen cuota.

## Recorrido de la aplicación

| Sección | Uso |
|---|---|
| Inicio | Indicadores de la última ruta, vista previa y escenario académico. |
| Asistente IA | Chat con memoria acotada, consultas sugeridas, citas y trazas opcionales. |
| Planificador de rutas | Edita hasta cinco pedidos, verifica ubicaciones y calcula. El editor JSON se conserva en el panel avanzado. |
| Lectura de comandas | Valida PNG/JPEG, extrae campos con Gemini y permite corregirlos. La comanda confirmada se puede incorporar al planificador o consultar desde el chat. |
| Comparación de algoritmos | Contrasta kilómetros, minutos de reparto, milisegundos de cómputo y orden de paradas. |
| Registro de rutas | Solicita nombre, vehículo y autorización. Muestra y filtra el historial local. |
| Configuración | Estado de la clave, índices y consumo, con controles de reinicio. |
| Guía de demostración | Secuencia del caso principal y controles del Semillero. |

Las direcciones del escenario están en el catálogo local. **Verificar otra dirección** consulta Nominatim cuando no hay una coincidencia local. Revisa el candidato y confirma su incorporación antes de planificar. Las sucursales se distinguen por nombre y dirección. El cálculo exige un origen, fecha y hora, vehículo, recogida, entrega, tipo de alimento y minutos restantes de preparación de cada pedido.

## Arquitectura y agentes

```mermaid
flowchart TD
    UI["Streamlit · panel, planificador y chat"] --> O["LangChain create_agent · Gemini"]
    O <--> M["InMemorySaver · thread_id"]
    O --> N["Normativa · fragmentos y citas"]
    O --> L["Lugares · candidatos y sucursales"]
    N --> CN["Chroma · normativa, una sección por chunk"]
    L --> CL["Chroma · lugares, una ficha por chunk"]
    CN --- E["Embeddings de Gemini · coseno"]
    CL --- E
    UI --> V["Gemini visión · Comanda Pydantic"]
    V --> C["Confirmación de datos de la comanda"]
    C --> UI
    O --> P["Herramienta de planificación"]
    UI --> P
    P --> G["Dijkstra dirigido · matriz de kilómetros"]
    G --> R["Exacto con poda y vecino más cercano"]
    R --> F["Mapa Folium, itinerario y descargas"]
    O --> A["Solicitud de registro"]
    UI --> A
    A --> X["Autorización explícita en el formulario"]
    X --> H["Historial local JSONL"]
```

| Responsabilidad | Implementación |
|---|---|
| Normativa | `consultar_normativa` recupera fragmentos de los TXT y devuelve archivo, sección y título. El orquestador cita las referencias recuperadas y se abstiene si falta evidencia. |
| Lugares | `buscar_restaurante` combina recuperación coseno con nombres normalizados. Conserva las coordenadas en la metadata, junto con dirección y parroquia. Una coincidencia ambigua se presenta para aclaración. |
| Geografía | `geocodificar_direccion` consulta el catálogo primero y usa Nominatim como respaldo. `verificar_cobertura` contrasta los puntos con los polígonos y cita Políticas §2. |
| Planificación | `calcular_ruta` valida la solicitud, contrasta las ubicaciones con puntos verificados y llama al motor determinista. El cálculo y el mapa comparten el grafo dirigido. |
| Multimodal | Gemini devuelve una `Comanda` estructurada. Los campos ilegibles quedan vacíos para revisión. `consultar_comanda` recibe los datos de planificación confirmados sin teléfono. |
| Acción | `registrar_ruta` prepara una propuesta. El formulario autoriza la escritura y confirma el resultado real. Se conserva `salidas/registro_rutas.txt`, un objeto JSON por línea y un ID único por ruta. |

Gemini usa `temperature=0` para reducir la variación. El prompt conserva rol, formato, restricciones y dos ejemplos de extracción de datos faltantes. Los resultados de herramientas, textos e imágenes se tratan como datos. La memoria conserva hasta seis turnos previos completos dentro de un presupuesto de caracteres, y el historial visible pertenece a la sesión del navegador.

### RAG y uso de Gemini

- Los 19 fragmentos normativos se crean por sección numerada. Las 120 fichas se indexan una por establecimiento; se excluyen latitud y longitud del texto embebido.
- Chroma mantiene dos colecciones independientes con coseno. Los IDs incluyen el modelo y el contenido. Se reutilizan documentos vigentes, se regeneran los cambiados y un modelo de embeddings distinto usa otro espacio de colecciones.
- El modelo generativo predeterminado es `gemini-3.1-flash-lite`. Se conserva `gemini-embedding-2` de la configuración existente, en sustitución de la referencia preview de la práctica. Ambos modelos se configuran en `.env`.
- Normativa recupera hasta cuatro fragmentos. Los experimentos históricos observaron empate entre `top_k=2` y `top_k=4` en cuatro preguntas; la muestra no permite declarar un ganador. Se retienen cuatro para disponer de condiciones relacionadas. Las consultas repetidas reutilizan resultados dentro de la sesión.
- El agente responde con los fragmentos recuperados en la misma orquestación. La herramienta de rutas devuelve un resumen con métricas y paradas; el mapa HTML, el grafo y el resultado completo permanecen en Python.
- La configuración informa tokens medidos por Gemini cuando devuelve `usage_metadata`. La estimación de costo usa tarifas editables por millón, excluye embeddings y no representa facturación oficial.

## Motor de rutas y reglas

1. Se valida la cobertura de Mariscal Sucre, Iñaquito, Belisario Quevedo y Rumipamba. Cada punto se proyecta al nodo vial más cercano si está a un máximo de 250 m. La distancia desde ese nodo al inmueble queda fuera de la estimación.
2. **Dijkstra** calcula distancias dirigidas con peso `length`. Mantiene sentidos de circulación y toma la arista válida más corta entre aristas paralelas. El mapa utiliza las geometrías de esas aristas.
3. El **exacto con poda** minimiza kilómetros y desempata por menor duración dentro del modelo. La ruta es abierta y acaba en la última entrega. Para cinco pedidos hay como máximo 113.400 órdenes que cumplen la precedencia antes de podar.
4. El **vecino más cercano por pares** elige la recogida más próxima y entrega ese pedido antes de elegir el siguiente. Puede entregar una solución más larga o quedar sin solución.
5. El orden exige recoger antes de entregar y contempla tres pedidos simultáneos en moto. Se cuentan tres minutos de servicio por parada; las esperas de preparación cuentan para el reloj del recorrido. Desde el fin de la recogida al fin de la entrega, los máximos son 30 min para caliente, 45 min para fría y 20 min para helada. La moto usa 22 km/h y baja a 15 km/h entre las 17:00 y las 19:30.
6. El pago al repartidor suma USD 1,50 por entrega, USD 0,35 por km con carga y USD 1 por cada entrega antes de la mitad de su límite. Se validan turno y compartimentos conforme al manual.

El grafo está preparado para moto. El motor interno modela velocidad y capacidad de bicicleta, pero la aplicación rechaza emitir rutas en bicicleta sin red ciclable validada. También se rechazan viernes y sábados desde las 19:00 por requerir acceso a pie en el área del escenario. Los archivos normativos originales se mantienen como referencia de reglas.

## Escenario de demostración

1. Carga `imagenes/comanda_RA-2041.png` en **Lectura de comandas**, analiza y confirma los campos. Para una demostración sin Gemini, usa directamente el escenario de **Inicio**.
2. En el planificador, carga los cinco pedidos y revisa los supuestos. Salida desde Plaza Foch el 15/12/2026 a las 12:45. RA-2041 se prepara desde las 12:40 durante doce minutos, por lo que faltan siete minutos a la salida. Los otros pedidos se consideran listos y se declaran compartimentos separados.
3. Calcula y revisa las diez paradas, el mapa, los límites térmicos y la estimación de pago. Consulta las diferencias en **Comparación de algoritmos**.
4. Abre **Registro de rutas**, indica un nombre ficticio y moto, autoriza y verifica la fila en el historial.

| Escenario de cinco pedidos | Exacto | Vecino más cercano |
|---|---:|---:|
| Distancia | 10,71 km | 20,58 km |
| Reparto estimado | 65,3 min | 92,2 min |
| Pago estimado | USD 12,69 | USD 16,66 |

La reducción de distancia es del 47,95 % para este escenario. La interfaz calcula todas las cifras a partir del resultado; la duración del cómputo depende del equipo. Consulta las trazas históricas y los supuestos en [Resultados](docs/RESULTADOS.md) y [Fuentes y supuestos](docs/FUENTES_Y_SUPUESTOS.md).

## Pruebas y reproducción

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe experimentos.py
```

La suite usa el grafo real, contrasta el exacto con un oráculo de enumeración y prueba la navegación, la validación, el mapa, la comparación y el registro. Las pruebas de agentes simulan las respuestas de Gemini; otras pruebas abren Chroma local con embeddings de prueba para comprobar separación, reutilización y detección de cambios.

Ejecuta los siguientes comandos solo cuando se autorice consumo de cuota, con clave e índices ya preparados. El indicador `--confirmar-registro-demo` autoriza un registro ficticio separado del historial operativo. Los informes nuevos se guardan en `salidas/`, fuera de Git.

```powershell
.\.venv\Scripts\python.exe verificar_gemini.py
.\.venv\Scripts\python.exe verificar_flujo_completo.py --confirmar-registro-demo
.\.venv\Scripts\python.exe experimentos.py --gemini
```

## Estructura y fuentes

| Ruta | Contenido |
|---|---|
| `app.py` y `rapiandes/ui/` | Entrada Streamlit, páginas, componentes, formularios y estado de la sesión. |
| `rapiandes/agents.py`, `knowledge.py`, `ai_support.py` | Gemini y LangChain, RAG, validación de imágenes y errores. |
| `rapiandes/models.py`, `geography.py`, `routing.py`, `service.py` | Modelos Pydantic, cobertura, grafo, optimización y casos de uso. |
| `rapiandes/maps.py`, `persistence.py` | Mapa Folium y persistencia local de rutas asignadas. |
| `base_conocimiento/` | Políticas y manual ficticios de Netlife. |
| `datos_mapa/` | Fichas del Geoportal de Quito y grafo OpenStreetMap del curso (4.974 nodos y 10.427 aristas dirigidas). |
| `datos_adicionales/` e `imagenes/` | Polígonos de cobertura de OSM, coordenadas del caso, escenario y comanda de prueba. |
| `tests/`, `docs/`, `evidencias/` | Pruebas, guion técnico y resultados históricos. |

OpenStreetMap conserva su atribución en el mapa. La cobertura usa límites de OSM; las ubicaciones del catálogo son referencias de planificación. [Fuentes y supuestos](docs/FUENTES_Y_SUPUESTOS.md).

**Alcance.** Es un ejercicio académico con velocidades estimadas. El sistema carece de tráfico en vivo, GPS, acceso final a edificios y verificaciones físicas como peso, edad o equipamiento. Las salidas y el historial contienen datos operativos locales; utiliza únicamente datos ficticios para la exposición y conserva las claves y datos personales fuera de Git.
