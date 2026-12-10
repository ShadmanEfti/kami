import os

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = os.environ.get("KAMI_MODEL", "llama3.2:3b")
THINK = False
OLLAMA_OPTIONS = {"num_ctx": 8192}