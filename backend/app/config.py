import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Ensure backend/data directory exists
data_dir = Path(__file__).parent.parent.parent / "backend" / "data"
data_dir.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{data_dir / 'app.db'}")
LITELLM_BASE_URL = os.getenv("LITELLM_BASE_URL", "")
LITELLM_API_KEY = os.getenv("LITELLM_API_KEY", "")
LITELLM_MODEL = os.getenv("LITELLM_MODEL", "claude-sonnet-5-5")
AI_MODE = os.getenv("AI_MODE", "fallback")  # "auto" | "fallback"
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
