from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
import re
import shutil
from typing import Callable, Iterator, Optional

import jedi
from jedi.api.classes import Name

from sources import SrcFile, FileMan, SrcFragment


@dataclass
class OverviewSection:
    frag: SrcFragment
    name: str = "test"
    out_lines: list[str] = field(default_factory=list, repr=False)

    def _ensure_index(self, index: int) -> None:
        if index < len(self.out_lines):
            return
        padding = [''] * (index + 1 - len(self.out_lines))
        self.out_lines.extend(padding)

    @property
    def out_lines_filtered(self) -> Iterator[str]:
        started = False
        for line in self.out_lines:
            if line is None:
                continue
            if started or line.strip():
                started = True  # Trim empty-only lines from start
                yield line

    @property
    def content(self) -> str:
        return "\n".join(self.out_lines_filtered)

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

    def cut_lines(self, start: int, end: int) -> list[str]:
        if start < 0 or start >= len(self.out_lines):
            return []

        end = min(end, len(self.out_lines))
        if end <= start:
            return []

        cut_lines = self.out_lines[start:end]
        self.frag.exclude_range_indices(start, end)
        self.out_lines[start:end] = [None] * (end - start)
        return cut_lines

    def paste_lines(self, start: int, lines: list[str]) -> None:
        if not lines:
            return
        self._ensure_index(start + len(lines) - 1)
        end = start + len(lines)
        self.frag.include_range_indices(start, end)
        self.out_lines[start:end] = lines

    def save(self) -> None:
        p = self.src.skel_path / f"{self.name}-{self.src.base_name}.py"
        with open(p, 'w', encoding='utf-8') as f:
            f.write(self.content)


@dataclass
class PythonParser:
    src: SrcFile
    current_name: Name = None
    extra_lines_before_current: int = 0
    tags: list[str] = field(default_factory=list)
    sections: list[OverviewSection] = field(default_factory=list)
    decorator_re = re.compile(r"@(?P<name>\w+)")
    dispatch_methods: dict[str, Callable] = field(default_factory=dict, repr=False)

    @property
    def module_section(self) -> OverviewSection:
        if not self.sections:
            return None
        return self.sections[0]

    @property
    def current_section(self) -> OverviewSection:
        if not self.sections:
            return None
        return self.sections[-1]

    @property
    def parent_section(self) -> OverviewSection:
        if len(self.sections) < 2:
            return None
        return self.sections[-2]

    def push_new_section(self, name: str) -> OverviewSection:
        frg = SrcFragment(self.src)
        ret = OverviewSection(frg, name)
        self.sections.append(ret)
        return ret

    def push_module(self) -> OverviewSection:
        ret = self.push_new_section("module")
        self.claim_current_lines()
        return ret

    def push_class(self, name: str) -> OverviewSection:
        ret = self.push_new_section(f"class-{name}")
        self.claim_current_lines()
        return ret

    def pop(self) -> OverviewSection:
        assert self.current_section, "Nothing to pop"
        self.current_section.save()
        return self.sections.pop()

    def __post_init__(self) -> None:
        self.dispatch_methods.update(
            {
                'class': self.handle_class,
                'class-import': self.handle_module,
                '': self.handle_skip,
            }
        )

    def claim_current_lines(self) -> None:

        start = self.current_range[0]
        self.current_section.paste_lines(start, self.current_lines)

        if self.parent_section:
            self.parent_section.cut_lines(self.current_range[0], self.current_range[1])

    def handle_module(self) -> None:
        for line_loc, st in enumerate(self.current_lines):
            line = self.current_range[0] + line_loc
            self.module_section[line - 1] = st

    def handle_function(self) -> None:
        pass

    def handle_class(self) -> None:
        self.push_class(self.current_name.name)
        # self.pop()

    def handle_fail(self) -> None:
        raise NotImplementedError(f"Handler not implemented for {self.current_name}")

    def handle_skip(self) -> None:
        print(f"Skipping {self.current_name}")

    @cached_property
    def script(self) -> jedi.Script:
        return jedi.Script(path=self.src.path)

    @property
    def current_range(self) -> tuple[int, int]:
        if not self.current_name:
            return (1, len(self.src.lines))
        start_line, _ = self.current_name.get_definition_start_position()
        end_line, _ = self.current_name.get_definition_end_position()
        return (start_line - self.extra_lines_before_current - 1, end_line - 1)

    @property
    def current_lines(self) -> list[str]:
        start, end = self.current_range
        return self.src.lines[start : end + 1]

    def get_prev_lines(self) -> Iterator[str]:
        start, _ = self.current_range
        for i in range(start - 1, 0, -1):
            yield self.src.lines[i]

    @property
    def current_line(self) -> list[str]:
        return self.current_name.get_line_code()

    def find_tags(self) -> None:
        self.tags.clear()
        if "import" in self.current_line:
            self.tags.append("import")
        # prev_lines = self.current_name.get_line_code(10, -1)
        self.extra_lines_before_current = 0
        for pl in self.get_prev_lines():
            # Walk back through the lines to find any decorators.
            decors = PythonParser.decorator_re.findall(pl)
            if not decors:
                break  # No more (or any) are found
            self.tags += [f"@{d}" for d in decors]
            self.extra_lines_before_current += 1

    def parse_src(self) -> None:
        self.push_module()

        for name in self.script.get_names(all_scopes=True):
            # if self.parent_section:
            #     if name.>self.parent_section.
            self.current_name = name
            self.find_tags()

            self.dispatch_handler()
        self.pop()

    def parse_debug(self) -> None:

        self.push_new_section("debug")
        for name in self.script.get_names(all_scopes=True):
            self.current_name = name
            self.find_tags()
            self.debug_output()
        self.pop()

    def dispatch_handler(self) -> None:
        dispatch_keys = [self.current_name.type, '']
        for tag in self.tags:
            dispatch_keys.append(f"{self.current_name.type}-{tag}")

        # Try dispatch keys from most specific to least
        dispatch_keys.sort(key=len, reverse=True)

        for key in dispatch_keys:
            if key in self.dispatch_methods:
                self.dispatch_methods[key]()
                return
        raise NotImplementedError(f"Handler not found for:{dispatch_keys}")

    def debug_output(self) -> None:
        s = self.current_name
        ls = self.current_lines
        # print(f"{s.line:>3} {s.type[:10]:<10}|{s.name[:20]:<20}|{s.description[:30]:<30} ({len(ls)}){ls[:3]}")

        for line_loc, st in enumerate(self.current_lines):
            line = self.current_range[0] + line_loc
            if line_loc == 0:
                tp = f"{s.name[:10]}:{s.type}{''.join([f"-{t}" for t in self.tags])}"
            else:
                tp = "-" * 40

            formatted_line = f"{st+ '#':<82}{line:>3} {tp[:25]:<25}"
            prev_line = self.module_section[line]
            if prev_line:
                formatted_line = f"{prev_line} {tp[:25]:<25}"

            self.module_section[line - 1] = formatted_line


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

            parser = PythonParser(src)
            parser.parse_debug()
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
