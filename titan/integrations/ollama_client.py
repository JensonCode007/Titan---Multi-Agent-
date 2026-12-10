"""Small local-model adapter. Titan owns tool execution; Ollama only proposes calls."""
import httpx
from titan.config import OLLAMA_BASE_URL, MODEL_NAME, EMBED_MODEL


class OllamaClient:
    def __init__(self, base_url=OLLAMA_BASE_URL, model=MODEL_NAME, embed_model=EMBED_MODEL):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.embed_model = embed_model

    def _post(self, path, payload):
        try:
            with httpx.Client(timeout=180, trust_env=False) as client:
                response = client.post(self.base_url + path, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Ollama returned HTTP {exc.response.status_code}; check that the configured model is installed and supports tools.") from exc
        except httpx.RequestError as exc:
            raise RuntimeError("Cannot reach Ollama. Start Ollama and check OLLAMA_BASE_URL.") from exc

    def chat(self, messages, tools=None):
        payload = {"model": self.model, "messages": messages, "stream": False, "think": False}
        if tools:
            payload["tools"] = tools
        result = self._post("/api/chat", payload)
        message = result.get("message")
        if not isinstance(message, dict):
            raise RuntimeError("Ollama returned an invalid chat response.")
        return message

    def embed(self, text):
        result = self._post("/api/embed", {"model": self.embed_model, "input": text, "truncate": False})
        embeddings = result.get("embeddings")
        if not embeddings or not embeddings[0]:
            raise RuntimeError("Ollama returned an empty embedding.")
        return embeddings[0]
