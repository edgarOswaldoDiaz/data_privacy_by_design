# RAG Legalidad y Protección de la Información

**Versión 11.2 — proyecto académico de maestría**

Asistente documental local en español para consultar normas de protección de datos, regulación de IA, marcos técnicos y casos de uso académicos. Utiliza Ollama, ChromaDB y Streamlit. Prioriza fuentes oficiales, distingue documentos académicos, comprueba referencias recuperadas y permite respuestas documentales sin generación cuando procede.

No sustituye asesoría jurídica ni certifica cumplimiento; localizar un artículo o un identificador no demuestra que la interpretación sea correcta.

## Arquitectura

```mermaid
flowchart TD
    A[Streamlit: consulta] --> B[Clasificación de normativa y tema]
    B --> C{Ruta de recuperación}
    C --> D[Artículo exacto o tema]
    C --> E[Búsqueda vectorial]
    C --> F[Caso documentado]
    D --> G[ChromaDB]
    E --> G
    F --> G
    G --> H{Modo de respuesta}
    H --> I[Extracto o matriz documental]
    H --> J[Ollama: síntesis]
    I --> K[Validación y fuentes]
    J --> K
    K --> L[Respuesta y métricas]
```

## Instalación y demostración en Windows

Requisitos: Python 3.11, Git (si se clona), Ollama instalado y en ejecución, y acceso autorizado al índice evaluado. El equipo original utiliza Intel Core Ultra 7, 32 GB RAM y modelos ejecutados en CPU. Los tiempos dependen del equipo.

Abra PowerShell en la carpeta del proyecto:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull nomic-embed-text:latest
ollama pull llama3.2:3b
ollama pull qwen3:8b
ollama list
```

Las versiones de dependencias se tomaron del entorno original. El modo rápido utiliza llama3.2:3b y el profundo qwen3:8b; el índice utiliza embeddings de dimensión 768. No cambie el modelo de embeddings sin reconstruir y reevaluar el índice.

### Índice de datos: requisito para reproducir la evaluación

El repositorio distribuye código, catálogo, manifiesto y resultados de evaluación, no los textos completos de terceros ni el índice. **No se puede consultar el corpus únicamente con el código.** El índice real evaluado tiene 2,038 fragmentos en la colección `legalidad_proteccion_informacion`. En el equipo original se encuentra fuera de la carpeta del proyecto, en `C:\RAG_LEGALIDAD_DB\chroma_db`. La base antigua incluida dentro del ZIP original tiene 2,587 fragmentos y no debe sustituir a la evaluada.

En el equipo original, cerrar Streamlit y todos los procesos que utilizan ChromaDB. Ejecutar primero la comprobación de inventario (solo lectura):

```powershell
.\.venv\Scripts\python.exe preparar_demo.py --db "C:\RAG_LEGALIDAD_DB\chroma_db"
```

Si coincide, generar un paquete independiente (fuera de la base). Compartirlo únicamente por un medio privado y con los permisos necesarios:

```powershell
.\.venv\Scripts\python.exe preparar_demo.py --db "C:\RAG_LEGALIDAD_DB\chroma_db" --salida "..\RAG_indice_demo_privado.zip"
```

El script comprueba dimensión, cantidad y hash de los IDs contra la evaluación V11.2. No modifica la base original, no sobrescribe un ZIP existente y rechaza un WAL no vacío. Esta comprobación no garantiza igualdad de textos ni de estructura HNSW.

En el equipo receptor, extraer el paquete privado a un directorio externo nuevo, sin sobrescribir otra base. Ejemplo (ajustar ruta al ZIP recibido):

```powershell
Expand-Archive -Path "..\RAG_indice_demo_privado.zip" -DestinationPath ".\demo_privada"
$env:RAG_CHROMA_DIR = (Resolve-Path ".\demo_privada\chroma_db").Path
.\.venv\Scripts\python.exe preparar_demo.py --db "$env:RAG_CHROMA_DIR"
.\.venv\Scripts\python.exe probar_v11_1_local.py --db "$env:RAG_CHROMA_DIR"
```

Preferir un directorio fuera del repositorio. Si se usa `demo_privada` como en el ejemplo, está excluido por `.gitignore`. No distribuir este paquete sin autorización: puede contener extractos de materiales de terceros.

### Iniciar la aplicación

Con Ollama en ejecución y la variable anterior configurada:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Abrir http://localhost:8501. También se puede ejecutar `iniciar_app.bat`, que toma `RAG_CHROMA_DIR` si está definida, o busca `chroma_db` local y después la ruta original. Si la base está en otro directorio, configure la variable desde PowerShell o CMD antes de usarlo.

Consultas de demostración:

- ¿Cuáles son los ocho principios del artículo 5 de la LFPDPPP?
- ¿Qué establece el artículo 25 del RGPD?
- Explica el caso de uso documentado de LFPDPPP: LFPDPPP–México_casodeuso.md. Identifica escenario, riesgos, fundamento, acciones, controles y evidencias propuestas. Distingue fuente oficial y caso académico.

## Evaluación

El banco contiene 50 preguntas (48 positivas y dos controles negativos). Se conservan las evidencias tabulares originales y un informe comparativo.

| Indicador de la evaluación V11.2 | Resultado |
|---|---:|
| Consultas ejecutadas sin error | 50/50 |
| Positivas con cobertura de todos sus objetivos | 48/48 |
| Referencias directas localizadas | 101 |
| Referencias no validadas | 2 |
| Remisiones documentadas | 4 |
| Abstenciones en controles negativos | 2/2 |
| Respuestas con fin por longitud | 13 |
| Latencia media de recuperación | 0.813 s |
| Latencia media del motor | 56.183 s |
| Fragmentos iniciales/finales | 2038/2038 |

La cobertura de objetivos mínimos no mide exactitud semántica ni relevancia exhaustiva. Las 17 consultas con revisión requerida y las 13 generaciones con fin por longitud se documentan en el informe. Los resultados no garantizan precisión jurídica.

Pruebas de regresión (sin conexión al índice real):

```powershell
.\.venv\Scripts\python.exe probar_v11_1.py
.\.venv\Scripts\python.exe probar_v11_2.py
.\.venv\Scripts\python.exe probar_evaluador.py
.\.venv\Scripts\python.exe probar_paquete.py
```

Evaluación reproducible (con el índice restaurado):

```powershell
.\.venv\Scripts\python.exe evaluar_rag.py --fase recuperacion --db "$env:RAG_CHROMA_DIR"
.\.venv\Scripts\python.exe evaluar_rag.py --fase completa --modo auto --piloto --db "$env:RAG_CHROMA_DIR"
.\.venv\Scripts\python.exe evaluar_rag.py --fase completa --modo auto --db "$env:RAG_CHROMA_DIR"
```

La última ejecución completa tardó aproximadamente 47 minutos en el equipo original. Las nuevas salidas se guardan localmente en `resultados_evaluacion/`.

## Estructura

| Archivo o carpeta | Función |
|---|---|
| `app.py` | Interfaz Streamlit |
| `rag.py` | Recuperación y generación V11.2 |
| `citation_validator.py`, `documentary_refs.py` | Validación y referencias documentales |
| `case_matrix.py`, `legal_knowledge.py` | Matrices y conocimiento editorial |
| `config.py`, `src/` | Configuración y módulos de procesamiento |
| `ingest.py`, `ingest_nist.py` | Indexación original e incremental |
| `evaluar_rag.py`, `banco_50_rag.json` | Evaluación |
| `probar_*.py`, `resumir_revision.py` | Pruebas y apoyo a revisión |
| `preparar_demo.py`, `iniciar_app.bat` | Verificación, empaquetado privado e inicio |
| `docs/` | Informe, fuentes, manifiesto, evidencias y guía de limpieza |

El repositorio no incluye `.venv`, cachés, bases, respaldos, historiales de consultas, archivos temporales ni el clon de otro repositorio.

## Procedencia y reconstrucción

Ver [catálogo de fuentes](docs/catalogo_fuentes.csv) y [manifiesto de archivos disponibles](docs/manifest_corpus.json). El repositorio académico original es [data_privacy_by_design](https://github.com/edgarOswaldoDiaz/data_privacy_by_design). El commit que se encontró en el clon del proyecto original se registra en el manifiesto.

Los archivos de terceros requieren sus permisos correspondientes. No se atribuye al proyecto la autoría de dichas fuentes ni se concede licencia sobre ellas. El corpus original y sus documentos deben conservarse localmente. Los scripts de indexación se preservan como parte de la metodología: su ejecución requiere disponer del corpus autorizado, respetar sus rutas y usar un destino nuevo. No ejecutar indexación sobre la base de 2,038 fragmentos para realizar la demostración. Una reconstrucción puede producir un índice diferente; requiere nueva validación y evaluación.

## Evidencias y limitaciones

- [Informe de evaluación V11.1 y V11.2](docs/Informe_Evaluacion_RAG_V11_2.md).
- [Resumen V11.2](docs/evaluacion/v11_2/resumen.json) y [resultados por pregunta](docs/evaluacion/v11_2/resultados.csv).
- [Resumen V11.1](docs/evaluacion/v11_1/resumen.json).
- [Guía de limpieza y publicación](docs/LIMPIEZA.md).

Se preservaron los archivos del motor y de evaluación V11.2 sin cambiar su lógica. Se ajustó la ruta configurable de los scripts de carga y se incorporaron archivos de instalación y verificación. Las pruebas aisladas se ejecutaron sobre esta entrega; la instalación de dependencias en Windows, consulta con Ollama y restauración del índice real deben verificarse en el equipo receptor.
