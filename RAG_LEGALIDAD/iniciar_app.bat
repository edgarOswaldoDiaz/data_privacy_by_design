@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Entorno virtual no encontrado. Sigue la instalacion del README.
    pause
    exit /b 1
)
if not defined RAG_CHROMA_DIR (
    if exist "%CD%\chroma_db\chroma.sqlite3" (
        set "RAG_CHROMA_DIR=%CD%\chroma_db"
    ) else (
        set "RAG_CHROMA_DIR=C:\RAG_LEGALIDAD_DB\chroma_db"
    )
)
if not exist "%RAG_CHROMA_DIR%\chroma.sqlite3" (
    echo No se encontro el indice ChromaDB. Restaura el paquete privado segun el README.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
endlocal
