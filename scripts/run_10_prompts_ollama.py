"""
Прогон десяти заранее заданных промптов через Ollama ``/api/chat`` с хоста (как ``test_ollama_from_host.py``).

Использует ``requests`` и те же переменные окружения ``OLLAMA_BASE_URL``, ``OLLAMA_MODEL``.
"""

from __future__ import annotations

import argparse
import json
import sys

import requests

from test_ollama_from_host import (
    build_chat_payload,
    extract_assistant_content,
    get_base_url,
    get_default_model,
    parse_chat_response_json,
    post_json,
)


def default_prompts() -> list[str]:
    """
    Возвращает десять встроенных промптов для последовательного инференса.

    Тематика частично пересекается с задачей СМС-спама (лабораторная), плюс короткие проверочные запросы.

    Returns:
        list[str]: Ровно десять непустых строк запросов.
    """
    return [
        "В одном предложении: что такое спам в СМС?",
        "Классифицируй как 0 (не спам) или 1 (спам): «Привет, как дела?» Ответ одной цифрой.",
        "Классифицируй как 0 или 1: «Вы выиграли iPhone! Перейдите по ссылке» Ответ одной цифрой.",
        "Объясни zero-shot классификацию в двух предложениях.",
        "Напиши пример короткого few-shot промпта для бинарной классификации текста (без выполнения).",
        "Чем CoT отличается от прямого ответа? Максимум три предложения.",
        "Суммируй цифры в фразе «лабораторная работа 2026» как число (только ответ числом).",
        "Переведи на английском одним словом: «доставка».",
        "Верни строго JSON-объект с ключами reasoning (строка) и verdict (0 или 1) для текста: «URGENT you won money».",
        "Одним предложением: зачем провайдеру связи детектировать спам в СМС?",
    ]


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """
    Разбирает аргументы командной строки.

    Args:
        argv (list[str] | None): Список аргументов (как ``sys.argv[1:]``) или ``None`` для ``sys.argv``.

    Returns:
        argparse.Namespace: Результат ``argparse``.
    """
    parser = argparse.ArgumentParser(
        description="Последовательная отправка 10 встроенных промптов к Ollama на хосте.",
    )
    parser.add_argument(
        "--model",
        default=get_default_model(),
        help="Имя модели Ollama (по умолчанию из OLLAMA_MODEL или qwen2.5:0.5b).",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Печатать полный JSON ответа для каждого промпта вместо только текста ассистента.",
    )
    return parser.parse_args(argv)


def run_one_chat(
    url: str,
    model: str,
    prompt: str,
    *,
    raw: bool,
) -> tuple[bool, str]:
    """
    Выполняет один запрос ``POST /api/chat`` и форматирует вывод.

    Args:
        url (str): Полный URL ``/api/chat``.
        model (str): Имя модели Ollama.
        prompt (str): Текст пользовательского сообщения.
        raw (bool): Если ``True``, возвращает сырое тело ответа; иначе извлечённый текст ассистента.

    Returns:
        tuple[bool, str]: ``(успех, строка для печати)``; при ошибке успех ``False``, во втором элементе описание.
    """
    payload = build_chat_payload(model, prompt)
    try:
        _code, text = post_json(url, payload)
    except requests.HTTPError as exc:
        resp = exc.response
        status = resp.status_code if resp is not None else "?"
        detail = resp.text if resp is not None and resp.text else ""
        return False, f"HTTP ошибка: {status}\n{detail}".strip()
    except requests.RequestException as exc:
        return False, f"Сеть / запрос: {exc}"

    if raw:
        return True, text

    try:
        data = parse_chat_response_json(text)
    except json.JSONDecodeError as exc:
        return False, f"Не удалось разобрать JSON: {exc}\n{text}"

    reply = extract_assistant_content(data)
    return True, reply if reply else text


def main(argv: list[str] | None = None) -> int:
    """
    Прогоняет десять встроенных промптов и печатает нумерованные ответы.

    Args:
        argv (list[str] | None): Аргументы CLI; при ``None`` используется ``sys.argv[1:]``.

    Returns:
        int: ``0``, если все запросы успешны; ``1``, если хотя бы один завершился с ошибкой.
    """
    args = parse_args(argv)
    base = get_base_url()
    url = f"{base}/api/chat"
    prompts = default_prompts()

    if len(prompts) != 10:
        print(f"Ожидалось 10 промптов, задано {len(prompts)}", file=sys.stderr)
        return 1

    failed = 0
    for i, prompt in enumerate(prompts, start=1):
        print(f"--- [{i}/10] запрос ---", flush=True)
        print(prompt, flush=True)
        print(f"--- [{i}/10] ответ ---", flush=True)
        ok, out = run_one_chat(url, args.model, prompt, raw=args.raw)
        if ok:
            print(out, flush=True)
        else:
            failed += 1
            print(out, file=sys.stderr, flush=True)
        print(flush=True)

    if failed:
        print(f"Готово с ошибками: {failed} из {len(prompts)}", file=sys.stderr)
        return 1
    print("Все 10 запросов выполнены успешно.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
