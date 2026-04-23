# Лабораторная работа 2: NLP

Выполнила: Останина Анна Андреевна, М8О-408Б-22.

## Постановка задачи

— Бизнес-задача

Заказчик — провайдер сотовой связи. В рамках повышения удержания пользователей открыта
инициатива исследования борьбы со спамом в СМС посредством LLM технологий. Ваша задача —
предложить proof-of-concept прототип, иллюстрирующий применимость LLM к распознаванию спама.

— Инженерно-исследовательская задача
1. Обязательная инженерная часть (LLM-сервис):
- a) Поднять Docker контейнер от любого Ubuntu+Python базового образа (не slim версии).
Например с python:3.12.16-ubuntu22.04
- b) Развернуть внутри контейнера сервер ollama с моделью Qwen2.5:0.5B
- d) Протестировать работоспособность обращений к серверу ollama через терминал
- e) Собрать сервис на FastAPI внутри контейнера, оборачивающий ollama сервер одним
эндпоинтом на пересылку запросов и возвращение ответов.
- f) Сконфигурировать контейнер для проброса порта FastAPI вовне. Например внутри dockercompose.yml (потребуется перезапуск контейнера)
- g) Протестировать работоспособность LLM-сервиса.

— Стек
1. Docker
2. FastAPI
3. Ollama
4. Qwen2.5:0.5B

— Требования
1. Docker контейнер с проброшенными портами на сервер ollama
2. Инференс Qwen2.5:0.5B на сервере ollama, слушающий и отвечающий на запросы по HTTP
3. Скрипт вне контейнера, отправляющий запросы (curl или requests) на сервер ollama для LLM модели внутри контейнера
4. Dosctring документация всех функций

## Результат

В ходе выполнения лабораторной работы собран Docker-контейнер на **Ubuntu 22.04** с **Python 3.12**: внутри работают **Ollama** с моделью **qwen2.5:0.5b** (порт **11434**) и **FastAPI** с одним эндпоинтом `POST /chat`, пересылающим запросы в Ollama `/api/chat` (порт **8000**). С хоста к Ollama обращаются скрипты на **requests** — `scripts/test_ollama_from_host.py` и `scripts/run_10_prompts_ollama.py`.

## Инструкция по установке и запуску

Все команды — из **корня репозитория**.

1. **Клонирование**

   ```bash
   git clone <URL_этого_репозитория>.git
   cd cyber-phys-nlp
   ```

2. **Сборка образа**

   ```bash
   docker compose build
   ```

3. **Запуск**

   ```bash
   docker compose up -d
   ```

4. **Ожидание готовности** (первый запуск: в логах будет `pulling` модели, затем старт uvicorn)

   ```bash
   docker compose logs -f llm-service
   ```

   Дождитесь строк uvicorn о прослушивании `0.0.0.0:8000`.

5. **Проверка Ollama** (ответ JSON, HTTP 200):

   ```bash
   curl -sS http://127.0.0.1:11434/api/tags
   ```

   Пример запроса к модели из контейнера:

   ```bash
   docker compose exec llm-service ollama run qwen2.5:0.5b "Ответь одним словом: ОК"
   ```

6. **Проверка FastAPI** (тело ответа — JSON Ollama, как у `/api/chat`, HTTP 200):

   ```bash
   curl -sS http://127.0.0.1:8000/chat \
     -H "Content-Type: application/json" \
     -d '{"model":"qwen2.5:0.5b","messages":[{"role":"user","content":"Ответь одним словом: ОК"}],"stream":false}'
   ```

   В ответе должны быть поля вроде `message` и `"done":true`.

## Скрипты с хоста к Ollama

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-host.txt
```

Общие переменные: `OLLAMA_BASE_URL` (по умолчанию `http://127.0.0.1:11434`), `OLLAMA_MODEL` (по умолчанию `qwen2.5:0.5b`).

**Один запрос** — `scripts/test_ollama_from_host.py`:

```bash
python3 scripts/test_ollama_from_host.py "Напиши простой код калькулятора на Python"
```

Полный JSON ответа: `python3 scripts/test_ollama_from_host.py --raw "тест"`.

**Десять встроенных промптов подряд** — `scripts/run_10_prompts_ollama.py`: 

```bash
python3 scripts/run_10_prompts_ollama.py
```

По умолчанию печатается только текст ответа ассистента; полный JSON по каждому шагу: 
```bash
python3 scripts/run_10_prompts_ollama.py --raw
```

## Остановка и пересборка

Остановка:

```bash
docker compose down
```

После правок `Dockerfile` или `docker-compose.yml`:

```bash
docker compose down
docker compose up -d --build
```

Том `ollama_data` хранит `/root/.ollama` — повторный `pull` модели при пересоздании контейнера обычно не нужен.
