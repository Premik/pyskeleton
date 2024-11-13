# test_sources.py
import json
import random
import string
import sys
import textwrap
from functools import cached_property
from pathlib import Path

import pytest

from sources import ContentState, FileMan, SrcFile, SrcFragment

mock_py_content = textwrap.dedent(
    """\
    import foo.bar

    def func():
        pass

    class MyClass:
        
        def m1(self):
            pass
    """
)


mock_py_content_lines = mock_py_content.splitlines()


def mock_py_content_lines_str(start: int, end: int) -> str:
    return "\n".join(mock_py_content_lines[start:end])


class MockData:

    @cached_property
    def project_path(self) -> Path:
        # p = Path(tempfile.mkdtemp())
        p = Path("/tmp/work/sk")
        p.mkdir(exist_ok=True)
        return p

    @cached_property
    def mock_py_path(self) -> Path:
        base = self.project_path / "mock.py"
        return base
        # random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
        # return base.with_name(f"mock_{random_suffix}.py")

    def save_mock_py(self, content: str) -> None:
        with self.mock_py_path.open(mode='w') as f:
            f.write(content)

    @cached_property
    def _src1(self) -> SrcFile:
        self.save_mock_py(mock_py_content)
        return SrcFile(self.mock_py_path, self._file_man)

    @cached_property
    def _file_man(self) -> FileMan:
        return FileMan(self.project_path)

    @cached_property
    def frag1(self) -> SrcFragment:
        return SrcFragment(self._src1, [0, 1, 2, 3])

    @cached_property
    def frag2(self) -> SrcFragment:
        return SrcFragment(self._src1, [5, 6, 7, 8])

    @cached_property
    def src1(self) -> SrcFile:
        self._src1.fragments.append(self.frag1)
        self._src1.fragments.append(self.frag2)
        return self._src1

    @cached_property
    def file_man(self) -> FileMan:
        self._file_man.src_files[self.src1.path] = self.src1
        return self._file_man


mock = MockData()
