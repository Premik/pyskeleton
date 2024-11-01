from dataclasses import dataclass, field
from pathlib import Path

import jedi

from sources import SrcFile, FileMan, SrcFragment


@dataclass
class PythonParser:

    def parse_src(self, src: SrcFile) -> None:
        script = jedi.Script(path=src.path)
        for s in script.get_names():
            print(f"{s.line:>3} {s.type:<12} {s.description}")


@dataclass
class ProjectModel:
    proj_root_path: Path
    file_man: FileMan = field(init=False)
    parser: PythonParser = field(default_factory=PythonParser)

    def __post_init__(self) -> None:
        self.file_man = FileMan(proj_root_path=self.proj_root_path)

    def load_index(self)->None:
        

    def parse_all(self) -> None:
        for src in self.file_man.sources.values():
            self.parser.parse_src(src)


if __name__ == "__main__":
    pm = ProjectModel(Path("/wrk/dev/Skeleton"))
    pm.parse_all()
