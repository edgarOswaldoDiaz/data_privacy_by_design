import subprocess
from config import GITHUB_REPO, DATA_DIR

def sync_repository():
    DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
    if (DATA_DIR / ".git").exists():
        subprocess.run(["git", "-C", str(DATA_DIR), "pull", "--ff-only"],
                       check=True, capture_output=True, text=True)
        return "Repositorio actualizado."
    if DATA_DIR.exists():
        raise RuntimeError(f"La carpeta {DATA_DIR} existe y no es un clon Git.")
    subprocess.run(["git", "clone", "--depth", "1", GITHUB_REPO, str(DATA_DIR)],
                   check=True, capture_output=True, text=True)
    return "Repositorio clonado correctamente."
