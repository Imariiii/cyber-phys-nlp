"""
Клиент на хосте (вне контейнера): отправка запросов к Ollama ``/api/chat`` и вывод ответа модели.

HTTP выполняется библиотекой ``requests`` (см. ``requirements-host.txt``), как в требованиях к лабораторной.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import sys

import requests


def get_base_url() -> str:
    """
    Возвращает базовый URL Ollama (по умолчанию ``http://localhost:11434``).

    Returns:
        str: Базовый URL без завершающего слэша.
    """
    return os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")


def get_default_model() -> str:
    """
    Возвращает имя модели по умолчанию (переменная окружения ``OLLAMA_MODEL`` или ``qwen2.5:0.5b``).

    Returns:
        str: Строка с именем модели для Ollama.
    """
    return os.environ.get("OLLAMA_MODEL", "qwen2.5:0.5b")


def post_json(url: str, payload: dict) -> tuple[int, str]:
    """
    Отправляет POST с JSON-телом через ``requests`` и возвращает HTTP-код и сырое тело ответа.

    Args:
        url (str): Полный URL запроса.
        payload (dict): Словарь, передаваемый как JSON-тело (аргумент ``json=`` у ``requests.post``).

    Returns:
        tuple[int, str]: Кортеж ``(status_code, response_text)``.

    Raises:
        requests.HTTPError: Ответ с кодом 4xx/5xx после ``raise_for_status``.
        requests.RequestError: Ошибка сети, таймаут и т.п.
    """
    response = requests.post(url, json=payload, timeout=600)
    response.raise_for_status()
    return response.status_code, response.text


def parse_chat_response_json(raw_text: str) -> dict:
    """
    Парсит тело ответа Ollama ``/api/chat`` (один JSON-объект, ``stream: false``).

    Args:
        raw_text (str): Сырая строка ответа HTTP.

    Returns:
        dict: Распарсенный словарь.

    Raises:
        json.JSONDecodeError: Тело не является корректным JSON.
    """
    return json.loads(raw_text)


def extract_assistant_content(data: dict) -> str:
    """
    Достаёт текст ответа ассистента из JSON Ollama chat API.

    Args:
        data (dict): Объект ответа (поле ``message`` с вложенным ``content``).

    Returns:
        str: Строка ``content`` или пустая строка, если структура неожиданна.
    """
    message = data.get("message")
    if isinstance(message, dict):
        content = message.get("content")
        if isinstance(content, str):
            return content
    return ""


def build_chat_payload(model: str, user_text: str) -> dict:
    """
    Собирает тело запроса для ``/api/chat`` с одним пользовательским сообщением.

    Args:
        model (str): Имя модели в Ollama.
        user_text (str): Текст запроса пользователя.

    Returns:
        dict: Словарь для ``POST /api/chat`` с ``stream: false``.
    """
    return {
        "model": model,
        "messages": [{"role": "user", "content": user_text}],
        "stream": False,
    }


def stdin_has_immediate_data() -> bool:
    """
    Проверяет, есть ли уже байты во входном потоке (без блокирующего чтения).

    Нужна, чтобы не зависать при запуске без аргументов в среде без TTY и без данных в stdin.

    Returns:
        bool: ``True``, если можно безопасно вызвать ``sys.stdin.read()`` и ожидать данные или EOF.
    """
    if sys.stdin.isatty():
        return False
    try:
        readable, _, _ = select.select([sys.stdin], [], [], 0)
        return bool(readable)
    except (ValueError, OSError):
        return False


def resolve_user_prompt(prompt_parts: list[str]) -> str | None:
    """
    Определяет текст запроса: из аргументов командной строки или из stdin (pipe / heredoc).

    Args:
        prompt_parts (list[str]): Слова запроса, собранные argparse (может быть пустым списком).

    Returns:
        str | None: Непустая строка запроса либо ``None``, если ввод не задан (нужно показать справку).
    """
    if prompt_parts:
        return " ".join(prompt_parts).strip() or None
    if stdin_has_immediate_data():
        text = sys.stdin.read().strip()
        return text or None
    return None


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """
    Разбирает аргументы командной строки.

    Args:
        argv (list[str] | None): Список аргументов (как ``sys.argv[1:]``) или ``None`` для ``sys.argv``.

    Returns:
        argparse.Namespace: Результат ``argparse``.
    """
    parser = argparse.ArgumentParser(
        description="Отправка запроса к Ollama на хосте (модель внутри контейнера, порт 11434).",
    )
    parser.add_argument(
        "prompt",
        nargs="*",
        help="Текст запроса к LLM. Если не указан, читается stdin (удобно для pipe).",
    )
    parser.add_argument(
        "--model",
        default=get_default_model(),
        help="Имя модели Ollama (по умолчанию из OLLAMA_MODEL или qwen2.5:0.5b).",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Печатать полный JSON ответа вместо только текста ассистента.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """
    Отправляет запрос к Ollama и печатает ответ (текст или полный JSON).

    Args:
        argv (list[str] | None): Аргументы CLI; при ``None`` используется ``sys.argv[1:]``.

    Returns:
        int: ``0`` при успехе, ``1`` при ошибке или пустом запросе.
    """
    args = parse_args(argv)
    user_text = resolve_user_prompt(args.prompt)
    if user_text is None:
        print(
            "Укажите запрос: python3 scripts/test_ollama_from_host.py \"Ваш текст\"\n"
            "или передайте текст через stdin: echo \"Ваш текст\" | python3 scripts/test_ollama_from_host.py",
            file=sys.stderr,
        )
        return 1

    base = get_base_url()
    url = f"{base}/api/chat"
    payload = build_chat_payload(args.model, user_text)

    try:
        code, text = post_json(url, payload)
    except requests.HTTPError as exc:
        resp = exc.response
        status = resp.status_code if resp is not None else "?"
        print(f"HTTP ошибка: {status}", file=sys.stderr)
        if resp is not None and resp.text:
            print(resp.text, file=sys.stderr)
        return 1
    except requests.RequestException as exc:
        print(f"Сеть / запрос: {exc}", file=sys.stderr)
        return 1

    if args.raw:
        print(text)
        return 0 if code == 200 else 1

    try:
        data = parse_chat_response_json(text)
    except json.JSONDecodeError as exc:
        print(f"Не удалось разобрать JSON ответа: {exc}", file=sys.stderr)
        print(text, file=sys.stderr)
        return 1

    reply = extract_assistant_content(data)
    if reply:
        print(reply)
    else:
        print(text)
    return 0 if code == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
