from pathlib import Path
import os
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "github_repo"
CHROMA_DIR = Path(os.getenv("RAG_CHROMA_DIR", r"C:\RAG_LEGALIDAD_DB\chroma_db"))
COLLECTION_NAME = "legalidad_proteccion_informacion"
GITHUB_REPO = "https://github.com/edgarOswaldoDiaz/data_privacy_by_design.git"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
CHAT_MODEL = "llama3.2:3b" ##CAMBIAR EL MODELO DE OLLAMA ###
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text:latest")
TOP_K = 5
CHUNK_SIZE = 900
CHUNK_OVERLAP = 120
