import re
import shutil
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Callable, Iterator

import jedi
from jedi.api.classes import Name, BaseSignature

from sources import FileMan, SrcFile, SrcFragment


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
        self.clear_lines(start, end)
        self.frag.exclude_range_indices(start, end)
        return cut_lines

    def paste_lines(self, lines: Iterator[str], start: int = 0) -> None:
        for i, line in enumerate(lines, start=start):
            self[i] = line

    def clear_lines(self, start: int = 0, end: int | None = None) -> None:
        if end is None or start >= len(self.out_lines_raw):
            end = len(self.out_lines_raw) - 1
        if start < 0:
            start = 0

        if end < start:
            return
        self.out_lines_raw[start : end + 1] = [None] * (end - start + 1)

    def set_lines(self, lines: list[str], start: int = 0) -> None:
        self.clear_lines()
        self.paste_lines(lines, start)

    def save(self) -> None:
        p = self.src.skel_path
        if self.parent_name:
            p = p / self.parent_name
        p.mkdir(parents=True, exist_ok=True)
        p = p / f"{self.name}.py.txt"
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

    def __post_init__(self) -> None:
        self.dispatch_methods.update(
            {
                'module-import': self.handle_import,
                'class-import': self.handle_import,
                'function-import': self.handle_import,
                'function-@property': self.handle_property,
                'function-@cached_property': self.handle_property,
                'class': self.handle_class,
                'class.statement': self.handle_class_statement,
                'function': self.handle_function,
                '': self.handle_skip,
            }
        )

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
        self.claim_current_lines()
        return ret

    def push_module(self, name: str) -> OverviewSection:
        ret = self.push_new_section(f"module-{name}")
        return ret

    def push_class(self, name: str) -> OverviewSection:
        ret = self.push_new_section(f"class-{name}")
        ret.parent_name = ret.name
        return ret

    def push_function(self, name: str) -> OverviewSection:
        pn = self.current_section.name
        ret = self.push_new_section(f"function-{name}")
        ret.parent_name = pn

        return ret

    def pop(self) -> OverviewSection:
        cs = self.current_section
        assert cs, "Nothing to pop"
        self.sections.pop()
        parent_cs = self.current_section
        if cs.type in ["module", "class", "debug"]:
            cs.remove_blank_lines()
            cs.save()
            return cs
        parent_cs.paste_lines(cs.out_lines(), cs.frag.start)
        return cs

    def claim_current_lines(self) -> None:
        start = self.current_range[0]
        end = self.current_range[1]
        for line_loc, st in enumerate(self.current_lines):
            line = start + line_loc
            self.current_section[line] = st

        self.current_section.frag.include_range_indices(start, end)

        if self.parent_section:
            self.parent_section.cut_lines(start, end)

    def handle_import(self) -> None:
        cs = self.current_section
        cs.clear_lines(self.current_range[0], self.current_range[1])

    def handle_function(self) -> None:
        cn = self.current_name
        if len(cn.get_signatures()) != 1:
            raise ValueError(f"Expected one signature, but found {len(cn.get_signatures())} {cn} {self.current_range}.")
        self.push_function(cn.name)
        sig: BaseSignature = cn.get_signatures()[0]
        cs = self.current_section

        sum = f"{cn.get_type_hint()}"
        sum = re.sub(r'self\s*,?', '', sum)
        q = "[\"']?"
        sum = re.sub(f'{q}', '', sum)
        sum = re.sub(r'\s+', '', sum)
        # sum = re.sub(f'_+', '_', sum)
        sum = re.sub(f'->\s*{q}None{q}', '', sum)
        tags = ''.join(self.tags)
        if tags:
            tags += ' '
        sum = f"{tags}{sum}"
        cs.set_lines([sum])
        # cs.remove_whitespaces()

    def handle_class_statement(self) -> None:
        cs = self.current_section
        cn = self.current_name
        code = cn.get_line_code()
        code = re.sub(r'\s+', '', code)
        cs.paste_lines([code], self.current_range[0])
        # cs.set_lines(["FOO"], cs.frag.start)
        # cs.clear_lines(self.current_range[0], self.current_range[1])
        # cs.remove_whitespaces()

    def handle_property(self) -> None:
        cn = self.current_name
        self.push_function(cn.name)
        cs = self.current_section
        function_signature = cn.get_line_code()
        # Regular expression to find return type hint
        match = re.search(r'(->\s*[a-zA-Z_][a-zA-Z0-9_]*)', function_signature)
        return_type = ""
        if match:
            return_type = match.group(1)
        sum = f"{cn.name}{return_type}"
        cs.set_lines([sum])
        cs.remove_whitespaces()

    def handle_class(self) -> None:
        self.push_class(self.current_name.name)

    def handle_fail(self) -> None:
        raise NotImplementedError(f"Handler not implemented for {self.current_name}")

    def handle_skip(self) -> None:
        s = self.current_name
        cr = self.current_range

        print(f"Skipping {cr[0]:>3}{cr[1]:>3} {s.name[:10]:>10}:{s.type:12} {s}")

    @cached_property
    def script(self) -> jedi.Script:
        return jedi.Script(path=self.src.path)

    @property
    def current_range(self) -> tuple[int, int]:
        if not self.current_name:
            return (0, len(self.src.lines) - 1)
        start_line, _ = self.current_name.get_definition_start_position()
        end_line, _ = self.current_name.get_definition_end_position()
        # Convert lines to start from 0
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

    def pop_if_neded(self, line_end: int) -> None:
        while self.sections and line_end > self.current_section.frag.end:
            self.pop()

    def parse_src(self) -> None:
        self.push_module(self.src.base_name)

        for name in self.script.get_names(all_scopes=True, definitions=True):
            # if self.parent_section:
            #     if name.>self.parent_section.
            self.current_name = name
            self.pop_if_neded(self.current_range[1])

            self.find_tags()

            self.dispatch_handler()
        self.pop()

    def parse_debug(self) -> None:

        self.push_new_section("module-debug")
        self.module_section.clear_lines()
        for name in self.script.get_names(all_scopes=True):
            self.current_name = name
            self.find_tags()
            self.debug_output()
        self.pop()

    def dispatch_handler(self) -> None:

        # parent_type = self.current_section.parent_type
        parent_type = self.current_section.type
        if parent_type:
            parent_type += "."

        dispatch_keys = [self.current_name.type, f"{parent_type}{self.current_name.type}", '']

        for tag in self.tags:
            dispatch_keys.append(f"{self.current_name.type}-{tag}")
            dispatch_keys.append(f"{parent_type}{self.current_name.type}-{tag}")

        dispatch_keys = list(dict.fromkeys(dispatch_keys))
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

            formatted_line = f"{st+ '#':<82} {tp[:25]:<25}"
            prev_line = self.module_section[line]
            if prev_line:
                formatted_line = f"{prev_line} {tp[:25]:<25}"

            self.module_section[line] = formatted_line


@dataclass
class ProjectModel:
    proj_root_path: Path

    file_man: FileMan = field(init=False)

    def __post_init__(self) -> None:
        self.file_man = FileMan(proj_root_path=self.proj_root_path)

    def parse_all(self) -> None:
        self.file_man.detect_changes()
        for src in self.file_man.src_files.values():
            # if "1" not in str(src.path):
            #     continue
            parser = PythonParser(src)
            parser.script
            parser.parse_src()

            parser = PythonParser(src)
            parser.script
            parser.parse_debug()
            # break


if __name__ == "__main__":
    root = Path("/wrk/dev/Skeleton")
    trg = Path("/tmp/work/skel")
    if trg.exists() and trg.is_dir():
        shutil.rmtree(trg)
    trg.mkdir(exist_ok=True)

    sk_path = root / "skels"
    if not sk_path.exists():
        sk_path.symlink_to(trg, target_is_directory=True)

    pm = ProjectModel(root)
    pm.parse_all()
    # pm.file_man.detect_changes()
