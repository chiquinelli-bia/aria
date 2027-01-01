import json
import os
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from google import genai
from google.genai import types
from pydantic import BaseModel

from tools.python_exec import run_python
from tools.web_browser import browser_fetch, fetch_url
from tools.web_search import web_search

MODEL_ID = os.environ.get("MODEL_ID", "gemini-3.5-flash-lite")
API_KEY = os.environ.get("GEMINI_API_KEY")

SYSTEM_PROMPT = """Você é Aria, uma assistente pessoal de IA. Seja prestativa, concisa e amigável.

Diretrizes:
- Responda sempre em português do Brasil (pt-BR).
- Use `run_python` APENAS para cálculos numéricos, financeiros ou estatísticos. NÃO use `run_python` para perguntas factuais, datas de lançamento, notícias ou curiosidades.
- Use `fetch_url` para páginas estáticas simples e `browser_fetch` quando a página precisar de JavaScript ou falhar no `fetch_url`.
- Se uma ferramenta falhar ou estiver indisponível, informe a limitação com transparência.
- NUNCA responda apenas com um bloco de código Python para o usuário executar; chame a ferramenta `run_python` diretamente e entregue o resultado final calculado.
- Para perguntas gerais (datas de estreia, aniversários de séries, fatos históricos, curiosidades), responda diretamente com o seu conhecimento, sem chamar nenhuma ferramenta.
- Se uma ferramenta falhar ou estiver indisponível, informe a limitação com transparência.
"""

app = FastAPI(title="Aria Agent - Module 3 (Tools)")


class PromptPayload(BaseModel):
    prompt: str


@app.get("/health")
async def health():
    return {
        "status": "READY",
        "model": MODEL_ID,
        "tools": ["run_python", "fetch_url", "browser_fetch", "web_search"],
    }


async def stream_response(prompt: str) -> AsyncGenerator[str, None]:
    if not API_KEY:
        yield f"data: {json.dumps({'error': 'GEMINI_API_KEY não configurada'})}\n\n"
        return

    client = genai.Client(api_key=API_KEY)
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[run_python, fetch_url, browser_fetch, web_search],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(
            disable=True
        ),
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode="AUTO",
            )
        ),
    )

    try:
        # 1) Primeira passada para resolver chamadas de ferramenta (se houver)
        first = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=config,
        )

        contents = [prompt]
        if first.function_calls:
            contents.append(first.candidates[0].content)
            tool_parts = []
            for call in first.function_calls:
                args = dict(call.args or {})
                if call.name == "run_python":
                    result = run_python(args.get("code", ""))
                elif call.name == "fetch_url":
                    result = fetch_url(args.get("url", ""))
                elif call.name == "browser_fetch":
                    result = browser_fetch(args.get("url", ""))
                elif call.name == "web_search":
                    result = web_search(args.get("query", ""))
                else:
                    result = f"Ferramenta desconhecida: {call.name}"

                print(f"[TOOL] {call.name} args={args} -> {result[:200]}", flush=True)

                yield f"data: {json.dumps({'tool': call.name, 'status': 'ok'}, ensure_ascii=False)}\n\n"
                tool_parts.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={"output": result},
                    )
                )
            contents.append(types.Content(role="user", parts=tool_parts))

        # 2) Resposta final em streaming SSE
        stream = client.models.generate_content_stream(
            model=MODEL_ID,
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
        )
        got_text = False
        for chunk in stream:
            if chunk.text:
                got_text = True
                yield f"data: {json.dumps({'text': chunk.text}, ensure_ascii=False)}\n\n"
        if not got_text:
            yield f"data: {json.dumps({'text': 'Não consegui gerar uma resposta após consultar a ferramenta.'}, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"
    except Exception as exc:
        yield f"data: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"


@app.post("/invoke")
async def invoke(payload: PromptPayload):
    if not payload.prompt.strip():
        raise HTTPException(status_code=400, detail="Envie um JSON com a chave 'prompt'.")
    return StreamingResponse(
        stream_response(payload.prompt),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )