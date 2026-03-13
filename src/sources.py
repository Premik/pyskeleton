import base64
import hashlib
import json
import os
from dataclasses import dataclass, field
from enum import Enum, auto
from functools import cached_property
from pathlib import Path
import re
from typing import Any, Generator, Iterator, Optional

from pathspec import PathSpec
import pathspec


def hash(s: str, digest=9) -> str:
    hash_bytes = hashlib.blake2s(s.encode('utf-8'), digest_size=digest).digest()
    return base64.b64encode(hash_bytes).decode('utf-8')


def hash_short(s: str) -> str:
    return hash(s, 3)


class ContentState(Enum):
    UNKNOWN = auto()
    NEW = auto()
    CHANGED = auto()
    UNCHANGED = auto()
    REMOVED = auto()


@dataclass
class SrcFragment:
    src: 'SrcFile' = field(compare=False, repr=False)
    line_indexes: list[int] = field(default_factory=list)
    state: ContentState = field(default=ContentState.UNKNOWN, repr=False)

    def __getitem__(self, index: int | slice) -> str | list[str]:
        if isinstance(index, slice):
            return [self.src.lines[i] for i in self.line_indexes[index]]
        return self.src.lines[self.line_indexes[index]]

    def __iter__(self) -> Generator[str, Any, None]:
        for i in self.line_indexes:
            yield self.src.lines[i]

    @property
    def content(self) -> str:
        return "\n".join(self)

    def to_json(self) -> dict[int, str]:
        if self.src.path.exists():
            return {i: hash_short(self.src.lines[i]) for i in self.line_indexes}
        else:
            return {}

    def merge_with(self, other: 'SrcFragment') -> 'None':
        self.line_indexes = sorted(set(self.line_indexes + other.line_indexes))

    def include_range_indices(self, start: int, end: int) -> None:
        new_indices = list(range(start, end + 1))
        self.line_indexes = sorted(set(self.line_indexes + new_indices))

    def exclude_range_indices(self, start: int, end: int) -> None:
        exclude_set = set(range(start, end + 1))
        self.line_indexes = sorted(i for i in self.line_indexes if i not in exclude_set)

    @property
    def start(self) -> int:
        if not self.line_indexes:
            return -1
        return self.line_indexes[0]

    @property
    def end(self) -> int:
        if not self.line_indexes:
            return -1
        return self.line_indexes[-1]

    @property
    def range_str(self) -> str:
        if self.end - self.start == 0:
            return f"({self.start+1})"
        return f"({self.start+1}-{self.end+1})"

    @staticmethod
    def of_json(src: 'SrcFile', json_dict: dict[int, str]) -> "SrcFragment":
        line_indexes = []
        state = ContentState.UNCHANGED

        for index_str, hashed in json_dict.items():
            index = int(index_str)
            line_indexes.append(index)
            # Check if the hash corresponds to the source line
            # if hash_short(src.lines[index]) != hashed:
            #     state = ContentState.CHANGED

        return SrcFragment(src=src, line_indexes=line_indexes, state=state)


@dataclass
class SrcFile:
    path: Path
    file_man: 'FileMan' = field(compare=False, repr=False)
    state: ContentState = ContentState.UNKNOWN
    fragments: list[SrcFragment] = field(default_factory=list, repr=False)
    _hash: str = None

    @cached_property
    def content(self) -> str:
        if self.path.exists():
            return self.path.read_text(encoding="utf8")
        else:
            return ""

    @cached_property
    def lines(self) -> list[str]:
        return self.content.splitlines()

    @cached_property
    def base_name(self) -> str:
        return self.path.stem

    @cached_property
    def module_path(self) -> str:
        rel_path = self.file_man.safe_relative_path(self.path)
        return str(rel_path)

    @cached_property
    def packages(self) -> list[str]:
        rel_path = self.file_man.safe_relative_path(self.path)
        return list(rel_path.parent.parts)

    @cached_property
    def skel_path(self) -> Path:
        if not self.file_man:
            raise ValueError("FileMan ref is null")
        ret = self.file_man.skel_path
        for pkg in self.packages:
            ret = ret / pkg
        ret = ret / self.base_name
        ret.mkdir(parents=True, exist_ok=True)
        return ret

    @property
    def hash(self) -> str:
        if self._hash is None:
            self.rehash()
        return self._hash

    def rehash(self) -> None:
        if self.path.exists():
            self._hash = hash(self.content)
        else:
            self._hash = None

    def set_fragments_state(self, state: ContentState) -> None:
        """Set the state on this file and all its fragments"""
        self.state = state
        for fragment in self.fragments:
            fragment.state = state

    def compare_content(self) -> None:
        if not self.path.exists():  # Set state as REMOVED if file no longer exists
            self.set_fragments_state(ContentState.REMOVED)
            return

        old_hash = self._hash
        self.rehash()

        if old_hash is None:  # New file
            self.set_fragments_state(ContentState.NEW)
            return
        if old_hash == self._hash:  # Content unchanged
            self.set_fragments_state(ContentState.UNCHANGED)
            return

        # Content changed
        self.set_fragments_state(ContentState.CHANGED)

    def to_json(self) -> dict:
        return {
            "path": str(self.path),
            "hash": self.hash,
            "fragments": [f.to_json() for f in self.fragments],
        }

    @staticmethod
    def of_json(json_dict: dict, file_man: 'FileMan') -> "SrcFile":
        src_file = SrcFile(path=Path(json_dict["path"]), file_man=file_man, _hash=json_dict["hash"])
        if "fragments" in json_dict:
            src_file.fragments = [SrcFragment.of_json(src_file, f) for f in json_dict["fragments"]]
        return src_file


@dataclass
class FileMan:
    proj_root_path: Path
    src_paths: list[Path] = field(default_factory=list)
    src_files: dict[Path, SrcFile] = field(default_factory=dict)
    skel_path: Path = field(init=False)
    cache_path: Optional[Path] = None
    includes: list[str] = field(default_factory=lambda: [".*"])
    excludes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.proj_root_path.is_dir() or not self.proj_root_path.exists():
            raise ValueError(f"Project root path {self.proj_root_path} must be an existing directory")

        self.skel_path = self.proj_root_path / "skels"
        self.skel_path.mkdir(exist_ok=True)

        if not self.cache_path:
            self.cache_path = Path(self.skel_path, "cache.json")

        if not self.src_paths:
            self.src_paths = [self.proj_root_path]

    @cached_property
    def gitignore(self) -> PathSpec:
        patterns = []
        # Collect patterns from all source paths
        for src_path in self.src_paths:
            gitignore_path = src_path / '.gitignore'
            if gitignore_path.exists():
                with open(gitignore_path) as f:
                    patterns.extend(f.readlines())

        # Also check project root if different from source paths
        if self.proj_root_path not in self.src_paths:
            gitignore_path = self.proj_root_path / '.gitignore'
            if gitignore_path.exists():
                with open(gitignore_path) as f:
                    patterns.extend(f.readlines())

        # Create a single PathSpec from all collected patterns
        return PathSpec.from_lines('gitwildmatch', patterns)

    def clear(self) -> None:
        self.src_files.clear()

    def load(self) -> None:
        self.clear()
        if not self.cache_path.exists():
            return
        with open(self.cache_path, encoding='utf-8') as f:
            json_data = json.loads(f.read())
        self.src_files = {Path(key): SrcFile.of_json(value, self) for key, value in json_data.items()}

    def save(self) -> None:
        json_data = {str(key): value.to_json() for key, value in self.src_files.items()}
        with open(self.cache_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2)

    @cached_property
    def summary_file_path(self) -> Path:
        return self.skel_path / "summary.py.txt"

    def detect_changes(self) -> None:
        self.load()

        for src_file_path in self.source_files():
            src_file = self.src_files.get(src_file_path, None)
            if not src_file:  # new file
                self.src_files[src_file_path] = SrcFile(src_file_path, self, ContentState.NEW)
                continue
            src_file.compare_content()
        for src_file in self.src_files.values():
            if src_file.state == ContentState.UNKNOWN:
                # Unknown -> has not been visited since load, means the file has been removed
                src_file.state = ContentState.REMOVED

    @cached_property
    def src_root(self) -> Path:
        if not self.src_paths:
            return self.proj_root_path

        # Convert paths to absolute and get parts
        abs_paths = [p.absolute() for p in self.src_paths]
        path_parts = [p.parts for p in abs_paths]

        common = []
        for parts in zip(*path_parts):  # Find common prefix among all paths
            if len(set(parts)) != 1:
                break
            common.append(parts[0])

        if not common:
            return self.proj_root_path

        return Path(*common)

    @cached_property
    def includes_rx(self) -> list[re.Pattern]:
        return [re.compile(p) for p in self.includes]

    @cached_property
    def excludes_rx(self) -> list[re.Pattern]:
        return [re.compile(p) for p in self.excludes]

    def rx_list_match(self, text: str, rx_list: list[re.Pattern]) -> bool:
        return any(rx.fullmatch(text) for rx in rx_list)

    def includes_match(self, text: str) -> bool:
        return self.rx_list_match(text, self.includes_rx)

    def excludes_match(self, text: str) -> bool:
        return self.rx_list_match(text, self.excludes_rx)

    @staticmethod
    def make_substring_match(pattern: str) -> str:
        return f".*{pattern}.*"

    def safe_relative_path(self, path: Path | str) -> Path:
        """
        Safely get a path relative to src_root, handling cases where the path is not within src_root.
        If the path is not within src_root, returns the path as is.
        """
        path = Path(path) if isinstance(path, str) else path
        try:
            return path.relative_to(self.src_root)
        except ValueError:
            # Path is not within src_root, return the path as is
            # This handles relative imports and files outside the source root
            return path

    def fn_match(self, filename: str) -> bool:
        # Early returns for non-Python files and gitignore matches
        if not filename.endswith('.py'):
            return False

        # Get relative path safely
        rel_path = self.safe_relative_path(filename)

        # Only check gitignore if the path is actually relative
        # (i.e., it was successfully made relative to src_root)
        if str(rel_path) != filename:
            if self.gitignore.match_file(str(rel_path)):
                return False

        # Check include/exclude patterns
        # Use relative path for matching to allow cleaner patterns
        match_target = str(rel_path)
        if not self.includes_match(match_target):
            return False

        if self.excludes_match(match_target):
            return False

        return True

    def source_files(self) -> Iterator[Path]:
        for src_path in self.src_paths:
            for dir, _, filenames in os.walk(src_path):
                dirpath = Path(dir)
                for filename in filenames:
                    filepath = dirpath / filename
                    if self.fn_match(str(filepath)):
                        yield filepath


if __name__ == "__main__":
    fm = FileMan(proj_root_path=Path("/wrk/dev/Skeleton"))
    # for src in fm.sources.values():
    #     print(src.lines)
