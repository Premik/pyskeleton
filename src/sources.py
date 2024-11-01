import base64
from dataclasses import dataclass, field
from enum import Enum, auto
from functools import cached_property
import os
from pathlib import Path
import hashlib


def hash(s: str, digest=9) -> str:
    hash_bytes = hashlib.blake2s(s.encode('utf-8'), digest_size=digest).digest()
    return base64.b64encode(hash_bytes).decode('utf-8')


def hash_short(s: str) -> str:
    return hash(s, 3)


class ContentState(Enum):
    NEW = auto()
    CHANGED = auto()
    REMOVED = auto()


@dataclass
class SrcFragment:
    src: 'SrcFile'
    line_indexes: list[int] = field(default_factory=list)


@dataclass
class SrcFile:
    path: Path
    fragments: list[SrcFragment] = field(default_factory=list)
    _hash: str = None

    @cached_property
    def content(self) -> str:
        return self.path.read_text(encoding="utf8")

    @cached_property
    def lines(self) -> list[str]:
        return self.content.splitlines()

    @property
    def hash(self) -> str:
        if self._hash is None:
            self.rehash()
        return self._hash

    def rehash(self) -> None:
        self._hash = hash(self.content)

    def to_json(self) -> dict:
        return {"path": str(self.path), "hash": self.hash}

    @staticmethod
    def of_json(json_dict: dict) -> "SrcFile":
        return SrcFile(path=Path(json_dict["path"]), _hash=json_dict["hash"])


@dataclass
class FileMan:
    proj_root_path: Path
    src_paths: list[Path] = field(default_factory=list)
    skel_path: Path = field(init=False)

    def __post_init__(self) -> None:
        if not self.proj_root_path.is_dir() or not self.proj_root_path.exists():
            raise ValueError(f"Project root path {self.proj_root_path} must be an existing directory")

        self.skel_path = self.proj_root_path / "skels"
        self.skel_path.mkdir(exist_ok=True)

        if not self.src_paths:
            self.src_paths = [self.proj_root_path]

    @cached_property
    def sources(self) -> dict[Path, SrcFile]:
        sources = {}
        for src_path in self.src_paths:
            for dirpath, _, filenames in os.walk(src_path):
                for filename in filenames:
                    if not filename.endswith('.py'):
                        continue
                    filepath = Path(dirpath) / filename
                    sources[filepath] = SrcFile(path=filepath)
        return sources


if __name__ == "__main__":
    fm = FileMan(proj_root_path=Path("/wrk/dev/Skeleton"))
    for src in fm.sources.values():
        print(src.lines)
