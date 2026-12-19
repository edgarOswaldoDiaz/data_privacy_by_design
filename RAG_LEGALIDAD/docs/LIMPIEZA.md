# Limpieza y publicación de la entrega

Trabajar sobre una nueva copia, no eliminar archivos de la carpeta original.

| Conservar en GitHub | Conservar fuera de GitHub |
|---|---|
| Código definitivo V11.2, módulos de ingesta, configuración sin credenciales | Base activa de 2,038 fragmentos: C:\RAG_LEGALIDAD_DB\chroma_db |
| Pruebas y banco de 50 preguntas | Base interna antigua de 2,587 fragmentos y respaldos, hasta confirmar que ya no se necesitan |
| README, requirements.txt, .gitignore | Corpus completo, documentos externos, PDFs y clon académico |
| Catálogo de fuentes, manifiesto y resultados tabulares seleccionados | Informes crudos y versiones anteriores (archivo histórico privado) |
| Scripts de instalación y verificación | Entorno .venv, cachés, temporales y paquete privado de demostración |

Exclusiones principales: .venv (aproximadamente 737 MB descomprimidos), __pycache__, *.pyc, diversas carpetas ChromaDB antiguas, .git del clon en data/github_repo, archivos ZIP y salidas de pruebas sin seleccionar. El índice de 2,038 fragmentos está fuera del ZIP original.

## Publicación

Crear un repositorio nuevo y vacío en GitHub, preferiblemente privado hasta verificar derechos de publicación. Extraer el ZIP de entrega limpia a una carpeta nueva e iniciar Git allí. No ejecutar git add en el directorio antiguo.

```powershell
git init
git add .
git status
git diff --cached --stat
git diff --cached --name-only
git commit -m "Entrega académica RAG V11.2"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/RAG_LEGALIDAD.git
git push -u origin main
```

Reemplazar TU_USUARIO por el usuario real. Revisar los archivos en staging antes de confirmar. No incluir secretos, bases, documentos no autorizados ni ZIP privados. No se recomienda usar git push --force. Si ya existe un repositorio propio con historial, no aplicar las instrucciones de repositorio vacío sin revisar su contenido y rama.

Conservar de manera independiente la copia original y el índice evaluado. La entrega GitHub no incluye la base; para demostrarla seguir el procedimiento privado del README.
