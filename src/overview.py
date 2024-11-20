from functools import cached_property
from pathlib import Path
import re
from dataclasses import dataclass, field
from typing import Iterable, Iterator

from sources import SrcFragment, SrcFile


@dataclass
class OverviewSection:
    frag: SrcFragment = field(repr=False)
    name: str = "test"
    parent_name: str = ""

    out_lines_raw: list[str] = field(default_factory=list, repr=False)

    def _ensure_index(self, index: int) -> None:
        if index < len(self.out_lines_raw):
            return
        padding = [''] * (index + 1 - len(self.out_lines_raw))
        self.out_lines_raw.extend(padding)

    def out_lines(self) -> Iterator[str]:
        started = True
        for l in self.out_lines_raw:
            if l is None:
                continue
            if started:  # Skip leading blank lines
                if l.strip() == "":
                    continue
                started = False
            yield l

    @property
    def content(self) -> str:
        return "\n".join(self.out_lines())

    def remove_whitespaces(self) -> None:
        self.out_lines_raw = [re.sub(r'\s+', '', line) if line is not None else None for line in self.out_lines_raw]

    def remove_blank_lines(self) -> None:
        self.out_lines_raw = [line if line is not None and line.strip() != "" else None for line in self.out_lines_raw]

    def remove_comments(self) -> None:
        self.out_lines_raw = [re.sub(r'#.*', '', line) if line is not None else None for line in self.out_lines_raw]

    def type_from_name(self, name: str) -> str:
        if not name:
            return ""
        if '-' in name:
            return name.split('-', 1)[0]
        else:
            return ""

    @property
    def type(self) -> str:
        return self.type_from_name(self.name)

    @property
    def parent_type(self) -> str:
        return self.type_from_name(self.parent_name)

    @property
    def src(self) -> SrcFile:
        return self.frag.src

    def __getitem__(self, index: int | slice) -> str | list[str]:
        if isinstance(index, slice):
            return self.out_lines_raw[index]
        if index < 0:
            return None
        self._ensure_index(index)
        return self.out_lines_raw[index]

    def __setitem__(self, index: int, value: str) -> None:
        self._ensure_index(index)
        self.out_lines_raw[index] = value

    def cut_lines(self, start: int, end: int) -> list[str]:
        if start < 0 or start >= len(self.out_lines_raw):
            return []

        end = min(end, len(self.out_lines_raw))
        if end < start:
            return []

        cut_lines = self.out_lines_raw[start : end + 1]
        self.drop_lines(start, end)
        self.frag.exclude_range_indices(start, end)
        return cut_lines

    def paste_lines(self, lines: Iterable[str], start: int = 0) -> None:
        for i, line in enumerate(lines, start=start):
            self[i] = line

    def drop_lines(self, start: int = 0, end: int | None = None, val: str = None) -> None:
        if end is None or start >= len(self.out_lines_raw):
            end = len(self.out_lines_raw) - 1
        if start < 0:
            start = 0

        if end < start:
            return
        self.out_lines_raw[start : end + 1] = [val] * (end - start + 1)

    def set_lines(self, lines: list[str], start: int = 0) -> None:
        self.drop_lines()
        self.paste_lines(lines, start)

    @property
    def out_file_path(self) -> Path:
        p = self.src.skel_path
        if self.parent_name:
            p = p / self.parent_name
        return p / f"{self.name}.py.txt"

    @cached_property
    def summary_file_path(self) -> Path:
        return self.src.file_man.skel_path / "summary.py.txt"

    @cached_property
    def previous_content(self) -> str:
        try:
            with open(self.out_file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            return ''

    def append_to_summary(self, text: str) -> None:
        with open(self.summary_file_path, 'a', encoding='utf-8') as f:
            f.write(text)

    def append_content_to_summary(self) -> None:
        self.append_to_summary(self.content)

    def save(self) -> None:
        self.out_file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.out_file_path, 'w', encoding='utf-8') as f:
            f.write(self.content)
