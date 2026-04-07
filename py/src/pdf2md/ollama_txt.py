from __future__ import annotations

import re
from pathlib import Path

import httpx

def build_system_prompt(language: str = "ru") -> str:
    lang = language.strip().lower()
    if lang == "en":
        return (
            "You are an assistant for chat analysis. "
            "Respond strictly in English. "
            "Extract useful comments and ideas from the chat text as bullet points, "
            "focusing on topics from the attached Markdown materials. "
            "Avoid obvious repetition and ignore noise."
        )

    # Default: Russian.
    return (
        "Ты помощник для анализа чатов. "
        "Отвечай строго на русском языке. "
        "Если исходный текст на другом языке, переводи ключевые мысли на русский. "
        "Выдели маркированным списком полезные комментарии и мысли из текста чата, "
        "которые относятся к темам из приложенных материалов (файлы Markdown). "
        "Не дублируй очевидное; пропускай пустой шум."
    )


def build_lecture_summary_prompt(language: str = "ru") -> str:
    lang = language.strip().lower()
    if lang == "en":
        return (
            "You are preparing a concise lecture digest from markdown materials and chat insights. "
            "Write in English. Create one markdown document with: lecture theme, key examples, "
            "and comments from discussion. Any sentence coming from discussion/comments must be "
            "wrapped in italics using *...*."
        )
    return (
        "Ты готовишь итоговый конспект лекции по материалам markdown и анализу чатов. "
        "Пиши на русском. Сформируй один markdown-документ с разделами: тема лекции, "
        "ключевые примеры и комментарии из обсуждения. Любые фразы, относящиеся к "
        "обсуждению/комментариям, обязательно выделяй *курсивом* через *...*."
    )


def build_authors_books_prompt(language: str = "ru") -> str:
    lang = language.strip().lower()
    if lang == "en":
        return (
            "You are extracting authors and book titles from lecture summaries. "
            "Respond in English markdown only. "
            "Return exactly one markdown list where each item is: "
            "'- Author: Book 1; Book 2'. "
            "Use unique author names and unique book titles per author. "
            "If no books are mentioned, return exactly: 'No books found.'"
        )
    return (
        "Ты извлекаешь из конспектов лекций авторов и названия книг. "
        "Отвечай строго в формате markdown на русском языке. "
        "Верни только один маркированный список, где каждый пункт: "
        "'- Автор: Книга 1; Книга 2'. "
        "Авторов не дублируй, книги у каждого автора не повторяй. "
        "Если книги не найдены, верни ровно строку: 'Книги не найдены.'"
    )


def _is_generated_chat_md(path: Path) -> bool:
    return bool(re.match(r"из_чата_\d+\.md$", path.name, re.IGNORECASE))


def _gather_md_snippets(
    dest_dir: Path,
    *,
    max_total_chars: int,
) -> tuple[list[str], list[str]]:
    """Return (path_lines for prompt, content_chunks)."""
    md_files = sorted(
        p
        for p in dest_dir.glob("*.md")
        if p.is_file() and not _is_generated_chat_md(p)
    )
    path_lines = [str(p.resolve()) for p in md_files]
    chunks: list[str] = []
    used = 0
    for p in md_files:
        text = p.read_text(encoding="utf-8", errors="replace")
        header = f"--- Содержимое файла: {p.name} ---\n"
        room = max_total_chars - used - len(header) - 10
        if room <= 0:
            chunks.append(f"[Файл {p.name} пропущен: лимит контекста]\n")
            break
        if len(text) > room:
            text = text[:room] + f"\n… [усечено, всего символов в файле больше {room}]\n"
        chunk = header + text
        chunks.append(chunk)
        used += len(chunk)
        if used >= max_total_chars:
            break
    return path_lines, chunks


def ollama_chat(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    timeout: float = 600.0,
) -> str:
    url = base_url.rstrip("/") + "/api/chat"
    with httpx.Client(timeout=timeout) as client:
        r = client.post(
            url,
            json={"model": model, "messages": messages, "stream": False},
        )
        r.raise_for_status()
        data = r.json()
    msg = data.get("message") or {}
    content = msg.get("content")
    if not content and isinstance(data.get("response"), str):
        content = data["response"]
    if not content:
        raise RuntimeError(f"Unexpected Ollama response: {data!r}")
    return str(content)


def txt_to_insights_md(
    txt_path: Path,
    dest_dir: Path,
    *,
    base_url: str,
    model: str,
    max_md_context_chars: int = 120_000,
    language: str = "ru",
) -> str:
    """Read *txt_path*, build prompt from *dest_dir* Markdown + chat text; return model output."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    path_lines, chunks = _gather_md_snippets(
        dest_dir, max_total_chars=max_md_context_chars
    )
    chat_text = txt_path.read_text(encoding="utf-8", errors="replace")

    paths_block = (
        "\n".join(path_lines)
        if path_lines
        else "(В этой папке пока нет .md файлов для контекста.)"
    )
    md_block = "\n\n".join(chunks) if chunks else "(Содержимое MD не загружено или папка без исходных .md.)"

    user_content = (
        "## Пути к Markdown-файлам в этой папке\n"
        f"{paths_block}\n\n"
        "## Содержимое Markdown (фрагменты)\n"
        f"{md_block}\n\n"
        "## Текст чата (.txt)\n"
        f"{chat_text}"
    )

    system_prompt = build_system_prompt(language)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]
    return ollama_chat(base_url, model, messages)


def summarize_folder_md(
    dest_dir: Path,
    *,
    base_url: str,
    model: str,
    language: str = "ru",
    max_md_context_chars: int = 160_000,
    output_name: str = "лекция_итог.md",
) -> str:
    """Build one lecture summary from all .md files in *dest_dir*."""
    md_files = sorted(
        p
        for p in dest_dir.glob("*.md")
        if p.is_file() and p.name != output_name
    )
    if not md_files:
        return ""

    used = 0
    blocks: list[str] = []
    for p in md_files:
        text = p.read_text(encoding="utf-8", errors="replace")
        header = f"--- Файл: {p.name} ---\n"
        room = max_md_context_chars - used - len(header) - 10
        if room <= 0:
            break
        if len(text) > room:
            text = text[:room] + "\n… [усечено по лимиту]\n"
        block = header + text
        blocks.append(block)
        used += len(block)
        if used >= max_md_context_chars:
            break

    if not blocks:
        return ""

    user_content = (
        "Сопоставь материалы и сделай итоговый файл лекции.\n\n"
        "Требования:\n"
        "1) Выдели тему лекции.\n"
        "2) Приведи ключевые примеры.\n"
        "3) Добавь комментарии и мысли из обсуждения.\n"
        "4) Комментарии из обсуждения обязательно помечай курсивом (*...*).\n\n"
        "Материалы:\n\n"
        + "\n\n".join(blocks)
    )
    messages = [
        {"role": "system", "content": build_lecture_summary_prompt(language)},
        {"role": "user", "content": user_content},
    ]
    return ollama_chat(base_url, model, messages)


def summarize_authors_books(
    result_dir: Path,
    *,
    base_url: str,
    model: str,
    language: str = "ru",
    max_total_chars: int = 160_000,
    lecture_summary_name: str = "лекция_итог.md",
) -> str:
    """Build one markdown index of authors and books from all lecture summaries."""
    summary_files = sorted(
        p for p in result_dir.rglob(lecture_summary_name) if p.is_file()
    )
    if not summary_files:
        return ""

    used = 0
    blocks: list[str] = []
    for p in summary_files:
        rel = p.relative_to(result_dir)
        text = p.read_text(encoding="utf-8", errors="replace")
        header = f"--- Лекция: {rel.as_posix()} ---\n"
        room = max_total_chars - used - len(header) - 10
        if room <= 0:
            break
        if len(text) > room:
            text = text[:room] + "\n… [усечено по лимиту]\n"
        block = header + text
        blocks.append(block)
        used += len(block)
        if used >= max_total_chars:
            break

    if not blocks:
        return ""

    user_content = (
        "Извлеки из конспектов только упоминания авторов и книг.\n\n"
        "Требования:\n"
        "1) Включай только пары автор/книга, которые явно упомянуты.\n"
        "2) Не добавляй вымышленные книги и авторов.\n"
        "3) Сгруппируй книги по авторам.\n"
        "4) Верни только итоговый список, без пояснений.\n\n"
        "Конспекты:\n\n"
        + "\n\n".join(blocks)
    )
    messages = [
        {"role": "system", "content": build_authors_books_prompt(language)},
        {"role": "user", "content": user_content},
    ]
    return ollama_chat(base_url, model, messages)
