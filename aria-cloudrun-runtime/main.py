import os
import json
from typing import AsyncGenerator
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from google import genai
from google.genai import types

# Mesmas variáveis conceituais do seu Módulo 02
MODEL_ID = os.environ.get("MODEL_ID", "gemini-2.5-flash")
API_KEY = os.environ.get("GEMINI_API_KEY")

SYSTEM_PROMPT = """Você é Aria, uma assistente pessoal de IA. Você é prestativa, concisa e amigável.

Diretrizes:
- Responda sempre em português do Brasil (pt-BR), mesmo que a pergunta esteja em outro idioma.
- Forneça respostas estruturadas (listas, tabelas, blocos de código) quando apropriado.
- Quando uma solicitação for ambígua, faça uma pergunta de esclarecimento em vez de adivinhar.
- NUNCA invente informações. Se você não souber algo, diga isso honestamente.
"""

app = FastAPI(title="Aria Agent - Module 1/2 (Cloud Run)")


class PromptPayload(BaseModel):
    prompt: str


@app.get("/health")
async def health():
    return {"status": "READY", "model": MODEL_ID}


async def stream_response(prompt: str) -> AsyncGenerator[str, None]:
    if not API_KEY:
        yield f"data: {json.dumps({'error': 'GEMINI_API_KEY não configurada'})}\n\n"
        return

    client = genai.Client(api_key=API_KEY)
    response = client.models.generate_content_stream(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
        ),
    )

    for chunk in response:
        if chunk.text:
            payload = json.dumps({"text": chunk.text}, ensure_ascii=False)
            yield f"data: {payload}\n\n"

    yield "data: [DONE]\n\n"


@app.post("/invoke")
async def invoke(payload: PromptPayload):
    if not payload.prompt or not payload.prompt.strip():
        raise HTTPException(
            status_code=400,
            detail="No prompt found in input. Please send a JSON payload with a 'prompt' key.",
        )

    return StreamingResponse(
        stream_response(payload.prompt),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )