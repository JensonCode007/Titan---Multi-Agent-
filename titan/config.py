import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")
MEMORY_DATABASE_URL = os.getenv("MEMORY_DATABASE_URL")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
MCP_SANDBOX_PATH = os.getenv("MCP_SANDBOX_PATH", "").strip()
MEMORY_ENABLED = os.getenv("TITAN_MEMORY_ENABLED", "false").lower() == "true"
PROMETHEUS_PORT = int(os.getenv("PROMETHEUS_PORT", "8000"))
