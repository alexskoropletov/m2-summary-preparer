# pdf2md

Конвертация **PDF**, **Word (.docx)** и **Excel (.xlsx / .xlsm)** в Markdown. Для PDF по умолчанию используется **PyMuPDF** (`engine=pymupdf`, лёгкий вариант без PyTorch). Опционально можно включить [**Marker**](https://github.com/VikParuchuri/marker) через `--engine auto` или `--engine marker`.

Дополнительно: **рекурсивная обработка папки** с зеркалированием структуры в каталог `result` и обработка **`.txt`** через локальный **Ollama** (модель по умолчанию `qwen3:8b`).

## Требования

- Python **3.10+**
- Для режима папок с `.txt`: установленный [Ollama](https://ollama.com), модель вроде `ollama pull qwen3:8b`

## Ollama через Docker Compose

В проект добавлен [`docker-compose.yml`](docker-compose.yml) с сервисом Ollama API на `http://127.0.0.1:11434` и инициализацией модели **`qwen3.5:0.8b`**.

```bash
cd py
docker compose up -d ollama
docker compose --profile init up ollama-pull-qwen
```

Проверка:

```bash
curl http://127.0.0.1:11434/api/tags
```

Использование этой модели в `pdf2md`:

```bash
make FILE=Статоплан ARGS="--result result --ollama-model qwen3.5:0.8b"
```

## Быстрый старт (Makefile)

Из каталога **`py`** (или из корня репозитория `parser` — там Makefile только вызывает `make -C py`):

```bash
cd py
make install    # первый раз: venv + pip install -e .
make            # по умолчанию: pdf2md celi.pdf (файл должен лежать в py/)
```

Свой файл и флаги:

```bash
make FILE=report.docx
make FILE=notes.pdf ARGS="--engine pymupdf"
make FILE=Статоплан ARGS="--result ../out --engine pymupdf"
make help
```

Справка по целям: **`make help`**.

## Установка вручную

```bash
cd py
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

Только базовые зависимости (без Marker): см. [`pyproject.toml`](pyproject.toml) — PyMuPDF, Typer, python-docx, openpyxl, httpx.

Опционально — полный конвейер Marker (тяжёлые зависимости, GPU при `--engine auto` или `--engine marker`):

```bash
pip install -e ".[marker]"
```

## Запуск CLI

После активации venv команда **`pdf2md`** доступна в `PATH`. Иначе:

```bash
./.venv/bin/pdf2md --help
./.venv/bin/python -m pdf2md --help
```

### Один файл

Поддерживаются расширения: **`.pdf`**, **`.docx`**, **`.xlsx`**, **`.xlsm`**.

```bash
pdf2md document.pdf
pdf2md report.docx
pdf2md sheet.xlsx
pdf2md book.xlsx -o out.md
pdf2md file.docx --stdout
```

PDF — выбор движка (по умолчанию `pymupdf`):

```bash
pdf2md doc.pdf                    # default: --engine pymupdf
pdf2md doc.pdf --engine pymupdf   # без PyTorch/GPU
pdf2md doc.pdf --engine auto      # Marker, если стоит pdf2md[marker], иначе PyMuPDF
pdf2md doc.pdf --engine marker    # только Marker (нужен pip install ".[marker]")
```

Дополнительные флаги Marker (для PDF): `--use-llm`, `--force-ocr`, `--paginate-output`, `--page-range`, `--config-json`, `--disable-image-extraction`, `--debug`. См. **`pdf2md --help`**.

Для PyMuPDF: **`--no-page-headers`** (убрать заголовки `## Page N`).

**Одиночный `.txt` через CLI не обрабатывается** — используйте режим папки ниже.

### Папка (рекурсивно)

Сохраняется структура подкаталогов в **`--result`** / **`-r`** (по умолчанию каталог **`result`** относительно текущей рабочей директории).

1. **Фаза 1:** все `.pdf`, `.docx`, `.xlsx`, `.xlsm` → соответствующие `.md` в зеркальных путях.
2. **Фаза 2:** каждый **`.txt`** → запрос к Ollama; ответ записывается как **`из_чата_1.md`**, **`из_чата_2.md`**, … **в той же выходной папке** (нумерация по порядку обхода внутри каталога).
3. **Фаза 3:** после завершения конвертации и анализа чатов Ollama сопоставляет все `.md` в каждой папке результата и создаёт **`лекция_итог.md`** (тема лекции, примеры и комментарии из обсуждения).
4. **Фаза 4:** после генерации всех `лекция_итог.md` создаётся общий файл **`книги.md`** в корне `--result` со списком упомянутых авторов и их книг по всем лекциям.

Пропускаются пути с сегментами, начинающимися с **`.`** (например `.git`).

```bash
pdf2md ./Статоплан --result ./result
pdf2md ./docs -r ./out --engine pymupdf
```

Параметры Ollama:

- **`--ollama-url`** — базовый URL API (по умолчанию из переменной **`OLLAMA_HOST`** или `http://127.0.0.1:11434`).
- **`--ollama-model`** — по умолчанию **`qwen3:8b`**.
- **`--md-context-chars`** — лимит суммарного текста `.md` из той же выходной папки, попадающего в промпт (по умолчанию 120000).
- **`--ollama-language`** — язык ответа для `.txt` в режиме папки: `ru` (по умолчанию) или `en`.

По умолчанию Ollama для `.txt` и итогового `лекция_итог.md` отвечает на русском (`--ollama-language ru`). В итоговом файле комментарии из обсуждения запрашиваются с выделением *курсивом*.

В режиме папки **нельзя** использовать **`--stdout`** и **`-o`** — только **`--result`**.

## Переменные окружения

| Переменная | Назначение |
|------------|------------|
| `OLLAMA_HOST` | URL Ollama, если не задан `--ollama-url` (должен быть с схемой, например `http://127.0.0.1:11434`) |

## Замечания по Marker и GPU

При **`--engine auto`** или **`--engine marker`** и установленном Marker конвертация PDF может загружать большие модели и использовать **GPU**.

При **пакетной обработке папки** модели Marker загружаются **один раз** на весь прогон; после каждого PDF вызываются `gc` и `torch.cuda.empty_cache()`, а конвертер и результат страницы явно удаляются — это снимает типичный рост VRAM из‑за повторной загрузки весов на каждый файл.

Если **одного PDF** не хватает по памяти или OOM сохраняется, используйте **`--engine pymupdf`**, не ставьте **`[marker]`**, либо по [документации PyTorch](https://docs.pytorch.org/docs/stable/notes/cuda.html) попробуйте, например, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.

## Python API

```python
from pathlib import Path
from pdf2md import (
    to_markdown,
    pdf_to_markdown,
    docx_to_markdown,
    xlsx_to_markdown,
    process_directory,
)

md = to_markdown("file.docx")  # или .xlsx, .pdf
md = pdf_to_markdown("scan.pdf", engine="marker", marker_options={"force_ocr": True})

process_directory(
    Path("входная_папка"),
    Path("result"),
    engine="pymupdf",
    ollama_base="http://127.0.0.1:11434",
    ollama_model="qwen3:8b",
    max_md_context_chars=120_000,
)
```

Для PDF словарь **`marker_options`** совместим с ключами CLI Marker (`use_llm`, `force_ocr`, и т.д.).

## Ограничения

- Форматы **`.doc`** и **`.xls`** не поддерживаются — нужны **`.docx`** / **`.xlsx`**.
- Качество PDF без текстового слоя (сканы) зависит от Marker/OCR или внешнего OCR.
- Лицензия **Marker** — GPL-3.0; вес моделей и коммерческое использование — по условиям проекта Marker / datalab.

## Структура каталога `py`

| Путь | Описание |
|------|----------|
| [`pyproject.toml`](pyproject.toml) | Зависимости и entry-point `pdf2md` |
| [`Makefile`](Makefile) | `make install`, `make` / `make run` |
| `src/pdf2md/` | Исходный код пакета |
| `PLAN-batch-dirs-ollama.md` | План фичи папок и Ollama (архив) |

В корне репозитория `parser` есть **`Makefile`**, который проксирует команды в **`py/`**.
