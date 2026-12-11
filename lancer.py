"""Lance FakeJob Detector : un seul serveur pour l'API et l'interface, puis ouvre le navigateur.

    python lancer.py            (après python installer.py)

Ctrl+C pour arrêter.
"""
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
HOST, PORT = "127.0.0.1", 8000
URL = f"http://{HOST}:{PORT}"


def open_browser_when_ready() -> None:
    for _ in range(120):
        try:
            with urllib.request.urlopen(f"{URL}/api/auth/config", timeout=1):
                webbrowser.open(URL)
                return
        except Exception:
            time.sleep(0.5)


def main() -> int:
    if not PYTHON.exists() or not (BACKEND / ".env").exists():
        print("Installation manquante : lancez d'abord  python installer.py")
        return 1

    accounts = ROOT / "comptes_demo.txt"
    print("=" * 78)
    print(f"  FakeJob Detector        {URL}")
    print(f"  Documentation de l'API  {URL}/api/docs")
    if accounts.exists():
        print(f"  Comptes de démo         {accounts.name}")
    print("  Connexion en 2 étapes : après le mot de passe, le lien de connexion")
    print("  s'affiche CI-DESSOUS (ligne « [email console] ... token=... »).")
    print("  Arrêter : Ctrl+C")
    print("=" * 78, flush=True)

    threading.Thread(target=open_browser_when_ready, daemon=True).start()
    try:
        return subprocess.run(
            [str(PYTHON), "-m", "uvicorn", "--factory", "fakejob.site:create_site",
             "--host", HOST, "--port", str(PORT)],
            cwd=BACKEND,
        ).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
