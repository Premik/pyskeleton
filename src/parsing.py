from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
import re
import shutil
from typing import Iterator, Optional

import jedi
from jedi.api.classes import Name

from sources import SrcFile, FileMan, SrcFragment


@dataclass
class OverviewSection:
    frag: SrcFragment
    name: str = "test"
    out_lines: list[str] = field(default_factory=list)

    def _ensure_index(self, index: int) -> None:
        if index < len(self.out_lines):
            return
        padding = [''] * (index + 1 - len(self.out_lines))
        self.out_lines.extend(padding)

    @property
    def content(self) -> str:
        return "\n".join(self.out_lines)

    @property
    def src(self) -> SrcFile:
        return self.frag.src

    def __getitem__(self, index: int | slice) -> str | list[str]:
        if isinstance(index, slice):
            return self.out_lines[index]
        self._ensure_index(index)
        return self.out_lines[index]

    def __setitem__(self, index: int, value: str) -> None:
        self._ensure_index(index)
        self.out_lines[index] = value

    def save(self) -> None:
        p = self.src.skel_path / f"{self.name}-{self.src.base_name}.py"
        with open(p, 'w', encoding='utf-8') as f:
            f.write(self.content)


@dataclass
class PythonParser:
    src: SrcFile
    current_name: Name = field(init=False)
    tags: list[str] = field(default_factory=list)
    root_section: OverviewSection = field(init=False)
    decorator_re = re.compile(r"@(?P<name>\w+)")

    def __post_init__(self):
        frg = SrcFragment(self.src)
        self.root_section = OverviewSection(frg, "globals")

    @cached_property
    def script(self) -> jedi.Script:
        return jedi.Script(path=self.src.path)

    @property
    def current_range(self) -> tuple[int, int]:
        """Returns tuple of (start_line, end_line) for current_name"""
        start_line, _ = self.current_name.get_definition_start_position()
        end_line, _ = self.current_name.get_definition_end_position()
        return (start_line, end_line)

    @property
    def current_lines(self) -> list[str]:
        """Returns source lines for current_name's definition"""
        start, end = self.current_range
        return self.src.lines[start - 1 : end]

    def get_prev_lines(self) -> Iterator[str]:
        start, _ = self.current_range
        for i in range(start - 2, -1, -1):
            yield self.src.lines[i]

    @property
    def current_line(self) -> list[str]:
        return self.current_name.get_line_code()

    def find_tags(self) -> None:
        self.tags.clear()
        if "import" in self.current_line:
            self.tags.append("import")
        # prev_lines = self.current_name.get_line_code(10, -1)
        for pl in self.get_prev_lines():
            # Walk back through the lines to find any decorators.
            decors = PythonParser.decorator_re.findall(pl)
            if not decors:
                break  # No more (or any) are found
            self.tags += [f"@{d}" for d in decors]

    def parse_src(self) -> None:
        for name in self.script.get_names(all_scopes=True):
            self.current_name = name
            self.find_tags()
            # Dynamically call handler method based on type
            handler_name = f"handle_{name.type}"
            handler = getattr(self, handler_name, self.handle_default)
            handler()
        self.root_section.save()

    def handle_classx(self) -> None:
        if self.current_name.line == 31:
            n = self.current_name
            print(n.infer())
            # exit(0)

        # print(self.current_name.get_definition())

        # Obtain start and end positions

        # print(f"Class {s.name} definition:")
        # print(f"  Starts at line {start_line}, column {start_col}")
        # print(f"  Ends at line {end_line}, column {end_col}")
        # for i in range(start_line - 1, end_line):
        #     print(f"{i+1:>3} {self.src.lines[i]}")

    def handle_default(self) -> None:
        s = self.current_name
        ls = self.current_lines
        print(f"{s.line:>3} {s.type[:10]:<10}|{s.name[:20]:<20}|{s.description[:30]:<30} ({len(ls)}){ls[:3]}")

        for line_loc, st in enumerate(self.current_lines):
            line = self.current_range[0] + line_loc
            if line_loc == 0:
                tp = f"{s.name[:10]}:{s.type}{self.tags}"
            else:
                tp = "-" * 30

            formatted_line = f"{st+ '#':<82}{line:>3} {tp[:20]:<20}"
            prev_line = self.root_section[line - 1]
            if prev_line:
                formatted_line = f"{prev_line} {tp[:20]:<20}"

            self.root_section[line - 1] = formatted_line


@dataclass
class ProjectModel:
    proj_root_path: Path

    file_man: FileMan = field(init=False)

    def __post_init__(self) -> None:
        self.file_man = FileMan(proj_root_path=self.proj_root_path)

    def parse_all(self) -> None:
        self.file_man.detect_changes()
        for src in self.file_man.src_files.values():
            parser = PythonParser(src)
            parser.parse_src()
            # break


if __name__ == "__main__":
    root = Path("/wrk/dev/Skeleton")
    sk_path = root / "skels"
    if sk_path.exists() and sk_path.is_dir():
        shutil.rmtree(sk_path)
    sk_path.mkdir()
    pm = ProjectModel(root)
    pm.parse_all()
    # pm.file_man.detect_changes()
