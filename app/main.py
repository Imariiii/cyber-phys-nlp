"""Точка входа FastAPI: прокси к Ollama chat API."""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import JSONResponse

OLLAMA_INTERNAL_URL = os.environ.get("OLLAMA_INTERNAL_URL", "http://127.0.0.1:11434")


def get_ollama_chat_url() -> str:
    """
    Возвращает полный URL эндпоинта Ollama `/api/chat` для текущей конфигурации.

    Returns:
        str: Строка URL вида ``http://127.0.0.1:11434/api/chat``.
    """
    base = OLLAMA_INTERNAL_URL.rstrip("/")
    return f"{base}/api/chat"


def normalize_chat_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Приводит тело запроса к виду, удобному для Ollama: по умолчанию отключает потоковый вывод.

    Args:
        payload (dict[str, Any]): JSON-тело входящего HTTP-запроса (совместимо с Ollama chat API).

    Returns:
        dict[str, Any]: Словарь для пересылки в Ollama (копия с ``stream: false``, если ключ не задан).
    """
    body = dict(payload)
    if "stream" not in body:
        body["stream"] = False
    return body


async def forward_chat_to_ollama(body: dict[str, Any]) -> tuple[int, Any]:
    """
    Синхронно с точки зрения вызывающего кода пересылает запрос в Ollama и возвращает статус и JSON.

    Args:
        body (dict[str, Any]): Тело запроса для ``/api/chat`` (поля ``model``, ``messages`` и т.д.).

    Returns:
        tuple[int, Any]: Кортеж ``(http_status, parsed_json)``, где ``parsed_json`` — ответ Ollama.

    Raises:
        httpx.RequestError: Сеть или соединение с Ollama недоступны.
        httpx.HTTPStatusError: Ollama вернул HTTP-ошибку.
    """
    url = get_ollama_chat_url()
    async with httpx.AsyncClient(timeout=httpx.Timeout(600.0)) as client:
        response = await client.post(url, json=body)
        response.raise_for_status()
        return response.status_code, response.json()


app = FastAPI(title="Ollama chat proxy", version="0.1.0")


@app.post("/chat")
async def chat(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    """
    Единственный эндпоинт сервиса: пересылает запрос в Ollama ``/api/chat`` и возвращает ответ.

    Args:
        payload (dict[str, Any]): JSON, совместимый с Ollama chat API (например ``model``, ``messages``).

    Returns:
        JSONResponse: ``JSONResponse`` с телом ответа Ollama и тем же HTTP-статусом (обычно 200).

    Raises:
        HTTPException: Ollama недоступен или вернул ошибку — 502/503 с пояснением.
    """
    body = normalize_chat_payload(payload)
    try:
        status_code, data = await forward_chat_to_ollama(body)
    except httpx.HTTPStatusError as exc:
        detail = {
            "error": "ollama_http_error",
            "status_code": exc.response.status_code,
            "body": exc.response.text,
        }
        raise HTTPException(status_code=502, detail=detail) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail={"error": "ollama_unreachable", "message": str(exc)},
        ) from exc

    return JSONResponse(status_code=status_code, content=data)
