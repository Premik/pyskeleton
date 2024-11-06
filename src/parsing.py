from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Optional

import jedi


from sources import SrcFile, FileMan, SrcFragment


@dataclass
class PythonParser:
    src: SrcFile
    current_name: jedi.api.classes.Name = field(init=False)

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

    def parse_src(self) -> None:
        for name in self.script.get_names(all_scopes=True):
            self.current_name = name
            # Dynamically call handler method based on type
            handler_name = f"handle_{name.type}"
            handler = getattr(self, handler_name, self.handle_default)
            handler()

    def handle_class(self) -> None:
        if self.current_name.line == 31:
            print(self.current_name)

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
        # print(f"      {self.src.lines[s.line - 1]}")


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
    pm = ProjectModel(Path("/wrk/dev/Skeleton"))
    pm.parse_all()
    # pm.file_man.detect_changes()
