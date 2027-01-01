import os
from google import genai
from google.genai import types

MODEL_ID = os.environ.get("MODEL_ID", "gemini-3.5-flash-lite")


def web_search(query: str) -> str:
    """Pesquisa informações atualizadas na web usando Google Search Grounding."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "GEMINI_API_KEY não configurada para busca."

    client = genai.Client(api_key=api_key)
    try:
        resp = client.models.generate_content(
            model=MODEL_ID,
            contents=f"Pesquise e responda de forma objetiva em pt-BR: {query}",
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
        return (resp.text or "").strip()[:3000] or "Nenhum resultado relevante encontrado."
    except Exception as exc:
        return f"Erro ao pesquisar na web: {exc}"