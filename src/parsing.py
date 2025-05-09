from math import e
import re
import shutil
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from turtle import st
from typing import Callable, Iterator
import traceback
import jedi
from jedi.api.classes import Name, BaseSignature

from sources import FileMan, SrcFile, SrcFragment
from overview import OverviewSection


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
                'module.statement': self.handle_module_statement,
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
        # if "debug" in cs.name:
        #     cs.save()
        #     return
        if cs.type in ["module", "class"]:
            cs.remove_comments()
            cs.remove_blank_lines()
            cs.save()
            cs.append_to_summary(f"\n\n# {self.src.module_path} {cs.frag.range_str}\n")
            cs.append_content_to_summary()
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
        cs.drop_lines(self.current_range[0], self.current_range[1])

    def handle_function(self) -> None:
        cn = self.current_name
        # if len(cn.get_signatures()) != 1:
        #     raise ValueError(f"Expected one signature, but found {len(cn.get_signatures())} {cn} {self.current_range}.")
        self.push_function(cn.name)
        # sig: BaseSignature = cn.get_signatures()[0]
        cs = self.current_section

        try:
            sum = f"{cn.get_type_hint()}"
        except Exception as e:
            # Probaby bug in Jedi, workaround by only using basic desc without types
            print(f"Exception: {str(e)}")
            traceback.print_exc()
            sum = cn.description

        sum = re.sub(r'self\s*,?', '', sum)
        q = "[\"']?"
        sum = re.sub(f'{q}', '', sum)
        sum = re.sub(r'\s+', '', sum)
        # sum = re.sub(f'_+', '_', sum)
        sum = re.sub(rf'->\s*{q}None{q}', '', sum)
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
        # if 'Ctx' in code:
        #     print(code)
        cs.paste_lines([code], self.current_range[0])
        # cs.set_lines(["FOO"], cs.frag.start)
        # cs.drop_lines(self.current_range[0], self.current_range[1])
        # cs.remove_whitespaces()

    def handle_module_statement(self) -> None:
        cs = self.current_section
        assert cs == self.module_section
        cn = self.current_name
        # code = cn.get_line_code()
        # if "TYPE_CHECKING" in code or code.strip() == "pass":
        #     cs.drop_lines(self.current_range[0], self.current_range[1])
        # Drop for now
        # cs.drop_lines(self.current_range[0], self.current_range[1])
        # cn = self.current_name
        # code = cn.get_line_code()
        # code = re.sub(r'\s+', '', code)
        # code = "XX"
        # cs.paste_lines([code], self.current_range[0])
        # cs.set_lines(["FOO"], cs.frag.start)
        # cs.drop_lines(self.current_range[0], self.current_range[1])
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

        # print(f"Skipping {cr[0]:>3}{cr[1]:>3} {s.name[:10]:>10}:{s.type:12} {s}")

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
    def current_range_str(self) -> str:
        start = self.current_range[0]
        end = self.current_range[1]
        if end - start == 0:
            return f"({start+1})"
        return f"({start+1}-{end+1})"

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
            self.find_tags()
            # if 'class Ctx' in name.get_line_code():
            #     pass
            # if self.current_range[0] > 273:
            #     print("")
            line_code = name.get_line_code()
            if "TYPE_CHECKING" in line_code or line_code.strip() == "pass":
                continue

            self.pop_if_neded(self.current_range[0])
            if not self.sections:
                break

            self.dispatch_handler()
        self.pop_if_neded(len(self.src.lines))  # After file end, to pop all section

    def parse_debug(self) -> None:

        self.push_new_section("module-debug")
        self.module_section.drop_lines(val="")
        for name in self.script.get_names(all_scopes=True):
            self.current_name = name
            self.find_tags()
            self.debug_output()
        # self.pop()
        self.current_section.save()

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

        line_code = self.current_name.get_line_code()
        # if "TYPE_CHECKING" in line_code or line_code.strip() == "pass":
        #     self.current_section.drop_lines(self.current_range[0], self.current_range[1])
        #     return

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
                # Create tag string separately to avoid nested f-string issues
                tag_str = ''.join([f"-{t}" for t in self.tags])
                tp = f"{s.name[:10]}:{s.type}{tag_str}"
            else:
                tp = "-" * 40

            formatted_line = f"{st+ '#':<82} {line+1:<3}{tp[:25]:<25}"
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
        vals = self.file_man.src_files.values()
        if not vals:
            raise RuntimeError(f"No src file matched in {self.file_man.src_paths}")
        for src in vals:
            print(src)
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
    # root = Path("/wrk/dev/Skeleton")
    root = Path("/wrk/ai/proj/text/unsloth/")

    trg = Path("/tmp/skels")
    if trg.exists() and trg.is_dir():
        shutil.rmtree(trg)
    trg.mkdir(exist_ok=True)

    sk_path = root / "skels"
    if not sk_path.exists():
        sk_path.symlink_to(trg, target_is_directory=True)

    pm = ProjectModel(root)
    pm.file_man.includes = ["model_art"]
    pm.parse_all()
    # pm.file_man.detect_changes()
