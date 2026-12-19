# Informe técnico de evaluación del RAG de Legalidad y Protección de la Información

**Proyecto académico — comparación V11.1 y V11.2**  
Fecha de evaluación: 18 de diciembre de 2026.

## 1. Objetivo y diseño de la evaluación

Comparar recuperación, trazabilidad de citas, abstención y latencia sobre el mismo banco de 50 preguntas (48 positivas y dos controles negativos). La evaluación se ejecutó en el equipo local del autor, en modo automático, con top_k = 5, colección legalidad_proteccion_informacion y 2,038 fragmentos. Los manifiestos de ambos experimentos reportan los mismos hashes del banco de preguntas y del inventario de identificadores, así como los mismos modelos por defecto (qwen3:8b y nomic-embed-text:latest). Esto permite comparar las métricas observadas, pero no garantiza que el contenido de todos los fragmentos o el estado de caché de los modelos sea idéntico.

## 2. Comparación cuantitativa

| Indicador | V11.1 | V11.2 |
|---|---:|---:|
| Consultas ejecutadas sin error | 50 | 50 |
| Consultas positivas con cobertura total | 47/48 | 48/48 |
| Cobertura macro de objetivos | 99.58 % | 100.00 % |
| Señales léxicas macro | 92.43 % | 92.53 % |
| Fragmentos objetivo (proxy macro) | 91.47 % | 91.54 % |
| Consultas con revisión requerida | 24 | 17 |
| Consultas con extracción directa | 12 | 15 |
| Llamadas LLM confirmadas | 35 | 32 |
| Fin por longitud | 12 | 13 |
| Referencias directas localizadas | 97 | 101 |
| Referencias no validadas | 36 | 2 |
| Remisiones documentadas | 5 | 4 |
| Menciones literales separadas | No medido | 65 |
| Controles negativos con abstención | 2/2 | 2/2 |
| Latencia media de recuperación (s) | 0.806 | 0.813 |
| Latencia media del motor (s) | 57.823 | 56.183 |
| P95 evaluador (s) | 198.883 | 175.448 |
| Tiempo acumulado evaluador (s) | 2891.831 | 2809.944 |
| Fragmentos iniciales/finales | 2038/2038 | 2038/2038 |

La duración acumulada del evaluador disminuyó de 48.20 a 46.83 minutos (2.83 %). El P95 disminuyó 11.78 %. Se ejecutaron tres llamadas generativas menos. En las diez preguntas del subconjunto previamente seleccionado, comparando las dos ejecuciones integrales, el tiempo fue de 276.894 a 66.302 s (76.06 % menos). No debe extrapolarse el rendimiento del subconjunto a todas las consultas.

La cobertura de objetivos indica que se recuperaron fuentes mínimas definidas previamente; no equivale a exhaustividad ni exactitud semántica. La nueva versión excluye de las citas interpretativas las menciones literales de los anexos y conserva estas últimas en una auditoría separada. Por ello, 36 y 2 alertas no son tasas equivalentes de error jurídico y la proporción 101/(101+2) = 98.06 % corresponde al nuevo alcance de validación documental.

## 3. Hallazgos de revisión de las respuestas

| Consulta(s) | Hallazgo observado | Acción recomendada |
|---|---|---|
| P07 | Recuperación completa tras incorporar el artículo 26; generación termina por longitud. | Mantener la recuperación y revisar completitud del texto. |
| P10, P15, P22 | La consulta se resuelve por extracción completa sin LLM. | Conservar ruta documental. |
| P39 | Referencia a artículo 5 de OCDE/LEGAL/0188 no localizada; la respuesta también se trunca. | Distinguir recomendación y principios de ley/artículo; verificar sección literal. |
| P41 | Referencia atribuida a artículo 15 de OCDE y mención numérica ambigua (1.5). | Citar secciones reconocidas bajo el tipo documental correspondiente. |
| P42 | Artículo 4 atribuido a ISO/IEC 42001, aunque el repositorio sólo contiene síntesis con encabezado 4. | No convertir encabezados editoriales en cláusulas jurídicas. |
| P30 | Identificador técnico SECCION 2.9 no validado. | Verificar identificadores contra los fragmentos oficiales antes de publicar. |
| P27, P32 | El control de salida rechazó la sección generativa; se devuelve aviso y evidencia, no explicación completa del caso. | Mejorar síntesis de casos NIST y recuperación de secciones sustantivas. |
| P40 | Señales léxicas 33.3 %; respuesta centrada parcialmente en introducciones y políticas generales. | Priorizar sección de principios del instrumento. |
| P46–P48 | Comparaciones finalizaron por stop, pero tardaron entre 175 y 243 s. | Revisar contenido y reducir contexto redundante antes de ajustar modelo. |
| P49–P50 | Abstención por falta de evidencia; no se generó una disposición ficticia. | Mantener ambos controles negativos. |

Las 13 generaciones que terminaron por límite de longitud en V11.2 son: P07, P12, P20, P26, P28, P31, P32, P33, P34, P36, P37, P39, P43. Esta señal exige revisión, aunque no prueba por sí sola que todos los textos estén incompletos.

## 4. Evidencia por pregunta

Se conserva el identificador original. La latencia es elapsed_seconds del evaluador; el estado es el de V11.2 y no constituye evaluación humana.

| ID | Marco | Tiempo V11.1 (s) | Tiempo V11.2 (s) | Modo V11.2 | Citas no localizadas | Fin de generación | Estado V11.2 |
|---|---|---:|---:|---|---:|---|---|
| P01 | LFPDPPP | 0.012 | 0.011 | extractivo | 0 | — | Referencias localizadas |
| P02 | LFPDPPP | 0.009 | 0.006 | extractivo | 0 | — | Referencias localizadas |
| P03 | LFPDPPP | 0.006 | 0.007 | extractivo | 0 | — | Referencias localizadas |
| P04 | LFPDPPP | 0.006 | 0.006 | extractivo | 0 | — | Referencias localizadas |
| P05 | LFPDPPP | 33.719 | 35.802 | generativo | 0 | stop | Referencias localizadas |
| P06 | LFPDPPP | 56.005 | 61.722 | generativo | 0 | stop | Referencias localizadas |
| P07 | LFPDPPP | 78.159 | 71.577 | generativo | 0 | length | Requiere revisión |
| P08 | LFPDPPP | 0.317 | 0.513 | documental_matriz | 0 | — | Referencias localizadas |
| P09 | LGPDPPSO | 0.027 | 0.020 | extractivo | 0 | — | Referencias localizadas |
| P10 | LGPDPPSO | 38.921 | 0.016 | extractivo | 0 | — | Referencias localizadas |
| P11 | LGPDPPSO | 0.022 | 0.016 | extractivo | 0 | — | Referencias localizadas |
| P12 | LGPDPPSO | 81.709 | 91.680 | generativo | 0 | length | Requiere revisión |
| P13 | LGPDPPSO | 80.588 | 104.860 | hibrido_controlado | 0 | stop | Referencias localizadas |
| P14 | RGPD | 0.052 | 0.025 | extractivo | 0 | — | Referencias localizadas |
| P15 | RGPD | 66.463 | 0.028 | extractivo | 0 | — | Referencias localizadas |
| P16 | RGPD | 0.038 | 0.027 | extractivo | 0 | — | Referencias localizadas |
| P17 | RGPD | 40.967 | 62.868 | generativo | 0 | stop | Referencias localizadas |
| P18 | RGPD | 0.050 | 0.031 | extractivo | 0 | — | Referencias localizadas |
| P19 | RGPD | 51.796 | 46.780 | generativo | 0 | stop | Referencias localizadas |
| P20 | RGPD | 92.834 | 95.173 | generativo | 0 | length | Requiere revisión |
| P21 | EU AI Act | 0.032 | 0.028 | extractivo | 0 | — | Referencias localizadas |
| P22 | EU AI Act | 99.183 | 0.032 | extractivo | 0 | — | Referencias localizadas |
| P23 | EU AI Act | 0.058 | 0.028 | extractivo | 0 | — | Referencias localizadas |
| P24 | EU AI Act | 0.046 | 0.029 | extractivo | 0 | — | Referencias localizadas |
| P25 | EU AI Act | 72.085 | 66.086 | hibrido_controlado | 0 | stop | Referencias localizadas |
| P26 | NIST AI RMF 1.0 | 90.257 | 109.078 | generativo | 0 | length | Requiere revisión |
| P27 | NIST AI RMF 1.0 | 94.393 | 95.947 | hibrido_controlado | 0 | stop | Requiere revisión |
| P28 | NIST AI 600-1 | 87.839 | 101.574 | generativo | 0 | length | Requiere revisión |
| P29 | NIST AI 600-1 | 77.992 | 80.464 | generativo | 0 | stop | Sin referencias comprobadas |
| P30 | NIST AI 600-1 | 87.764 | 84.762 | hibrido_controlado | 0 | stop | Requiere revisión |
| P31 | NIST Privacy Framework | 71.425 | 74.336 | generativo | 0 | length | Requiere revisión |
| P32 | NIST Privacy Framework | 82.008 | 80.435 | hibrido_controlado | 0 | length | Requiere revisión |
| P33 | OWASP | 84.067 | 97.652 | generativo | 0 | length | Requiere revisión |
| P34 | OWASP | 72.342 | 92.278 | generativo | 0 | length | Requiere revisión |
| P35 | OWASP | 72.177 | 92.180 | generativo | 0 | stop | Referencias localizadas |
| P36 | OWASP | 75.567 | 88.431 | generativo | 0 | length | Requiere revisión |
| P37 | OWASP | 61.770 | 72.052 | generativo | 0 | length | Requiere revisión |
| P38 | OECD | 52.915 | 64.935 | generativo | 0 | stop | Sin referencias comprobadas |
| P39 | OECD | 43.062 | 60.418 | generativo | 1 | length | Requiere revisión |
| P40 | OECD | 73.452 | 59.102 | generativo | 0 | stop | Sin referencias comprobadas |
| P41 | OECD | 53.856 | 49.232 | generativo | 1 | stop | Requiere revisión |
| P42 | ISO | 47.119 | 51.029 | generativo | 0 | stop | Requiere revisión |
| P43 | ISO | 46.007 | 56.369 | generativo | 0 | length | Requiere revisión |
| P44 | ISO | 42.625 | 52.905 | generativo | 0 | stop | Sin referencias comprobadas |
| P45 | ISO | 51.753 | 51.469 | generativo | 0 | stop | Sin referencias comprobadas |
| P46 | Comparativa | 198.883 | 175.448 | generativo | 0 | stop | Referencias localizadas |
| P47 | Comparativa | 285.845 | 242.225 | generativo | 0 | stop | Referencias localizadas |
| P48 | Comparativa | 245.543 | 240.198 | generativo | 0 | stop | Referencias localizadas |
| P49 | Control negativo | 0.038 | 0.026 | Abstención | 0 | — | Control negativo |
| P50 | Control negativo | 0.026 | 0.029 | Abstención | 0 | — | Control negativo |

## 5. Conclusión y siguientes pasos

El prototipo V11.2 demuestra la integración operativa del recuperador, del almacén vectorial, del generador local y de los controles de trazabilidad. Se obtiene cobertura documental completa de las preguntas positivas del banco y abstención en los dos controles negativos. La mejora de velocidad es marcada para artículos directos, pero moderada para el conjunto completo, debido al coste del generador en análisis técnicos y comparaciones.

Se recomienda conservar V11.2 como línea base estable, documentar los resultados e inspeccionar las 17 respuestas con revisión requerida. Antes de declarar exactitud jurídica o publicar conclusiones de cumplimiento, completar la revisión humana de correctitud, fidelidad, completitud y distinción de fuentes. Se puede aplicar una escala 0/1/2 por criterio con los archivos revision_manual.csv existentes. No se han modificado código ni base vectorial durante este análisis.

## 6. Fuentes de los resultados y reproducibilidad

- V11.1: 20261218_164253_066901_completa_auto.zip; configuración, resumen, detalles y resultados.
- V11.2: 20261218_175441_871786_completa_auto.zip; configuración, resumen, detalles y resultados.
- Banco SHA-256: 20ae519941eef353dbe55c04052706e9cd26225debb00d0781914c9dbb54e1ac.
- Inventario de IDs SHA-256: 843bb3c4c36ec41bd7bb2b77dbc4066201977cc2a036967cab9ca97c7c940630.
- Los valores de exactitud semántica y precisión de relevancia real permanecen nulos en ambos experimentos; no se realizó certificación jurídica, verificación de vigencia ni revisión humana integral.
