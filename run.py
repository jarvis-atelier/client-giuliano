import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the repo root (not cwd) so the app boots correctly
# regardless of how it's invoked (flask run, waitress-serve, NSSM service, etc).
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

from app import create_app

app = create_app(os.environ.get("FLASK_CONFIG", "dev"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
