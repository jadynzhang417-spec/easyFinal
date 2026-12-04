import re
from pathlib import Path
from typing import Any

MARKER_PATTERN = re.compile(r"\[(PAGE|SLIDE|PARAGRAPH|TABLE) (\d+)\]")


def clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def source_label(marker_type: str, number: str) -> str:
    labels = {
        "PAGE": "第{n}页",
        "SLIDE": "第{n}张幻灯片",
        "PARAGRAPH": "第{n}段",
        "TABLE": "表格{n}",
    }
    return labels.get(marker_type, "位置{n}").format(n=number)


def split_source_blocks(text: str) -> list[dict[str, str]]:
    matches = list(MARKER_PATTERN.finditer(text))
    if not matches:
        return [{"source": "原文件", "content": text}]
    blocks: list[dict[str, str]] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        if content:
            blocks.append(
                {
                    "source": source_label(match.group(1), match.group(2)),
                    "content": content,
                }
            )
    return blocks


def compact_paragraphs(text: str) -> list[str]:
    lines = [clean_line(line) for line in text.splitlines()]
    return [line for line in lines if len(line) >= 12 and not MARKER_PATTERN.fullmatch(line)]


def build_structured_note(text: str, original_name: str) -> dict[str, Any]:
    blocks = split_source_blocks(text)
    paragraphs = compact_paragraphs(text)
    if not paragraphs:
        paragraphs = [clean_line(text)[:800]]

    summary = " ".join(paragraphs[:3])[:600]
    sections: list[dict[str, Any]] = []
    for block in blocks[:12]:
        items = compact_paragraphs(block["content"])
        if not items:
            continue
        heading = items[0][:28] if len(items[0]) <= 36 else f"重点内容 {len(sections) + 1}"
        sections.append(
            {
                "title": heading,
                "content": items[:5],
                "source": block["source"],
            }
        )

    checklist = [f"复述：{paragraph[:42]}" for paragraph in paragraphs[:5]]
    return {
        "title": Path(original_name).stem,
        "summary": summary,
        "sections": sections
        or [{"title": "核心内容", "content": paragraphs[:8], "source": "原文件"}],
        "review_checklist": checklist,
    }
