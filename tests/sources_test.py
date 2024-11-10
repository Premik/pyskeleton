# test_sources.py
from functools import cached_property
import json
import tempfile
import textwrap
from attr import dataclass
import pytest
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch
from sources import SrcFile, SrcFragment, ContentState, FileMan
import pytest
import sys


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


class TestSrcFile:

    @cached_property
    def project_path(self) -> Path:
        # p = Path(tempfile.mkdtemp())
        p = Path("/tmp/work/sk")
        p.mkdir(exist_ok=True)
        return p

    @cached_property
    def mock_py_path(self) -> Path:
        return self.project_path / "mock.py"

    def save_mock_py(self, content: str) -> None:
        with self.mock_py_path.open(mode='w') as f:
            f.write(content)

    @cached_property
    def _src1(self) -> SrcFile:
        return SrcFile(self.mock_py_path, self._file_man)

    @cached_property
    def _file_man(self) -> FileMan:
        return FileMan(self.project_path)

    @cached_property
    def frag1(self) -> SrcFragment:
        return SrcFragment(self._src1, [0, 1, 2, 3])

    @cached_property
    def frag2(self) -> SrcFragment:
        return SrcFragment(self._src1, [4, 5])

    @cached_property
    def src1(self) -> SrcFile:
        self._src1.fragments.append(self.frag1)
        self._src1.fragments.append(self.frag2)
        return self._src1

    @cached_property
    def file_man(self) -> FileMan:
        self._file_man.src_files[self.src1.path] = self.src1
        return self._file_man

    def test_save_load_consistency(self) -> None:
        self.save_mock_py(mock_py_content)
        j1 = self.src1.to_json()
        j1_str = json.dumps(j1)
        j2 = json.loads(j1_str)
        src_loaded = SrcFile.of_json(j2, self._file_man)
        j3 = src_loaded.to_json()
        j3_str = json.dumps(j3)
        assert j3_str == j1_str, "The SrcFile object changed after saving and loading"

    def test_fileman_detect_unchanged(self) -> None:
        self.save_mock_py(mock_py_content)
        self.file_man.save()
        self.file_man.detect_changes()
        assert len(self.file_man.src_files) == 1
        (s1,) = self.file_man.src_files.values()
        assert s1.state == ContentState.UNCHANGED

    def test_fileman_detect_changed(self) -> None:
        self.save_mock_py(mock_py_content)
        self.file_man.save()
        self.save_mock_py(mock_py_content.replace("m1", "m1_renamed"))
        self.file_man.detect_changes()
        assert len(self.file_man.src_files) == 1
        (s1,) = self.file_man.src_files.values()
        assert s1.state == ContentState.CHANGED

    def test_fileman_detect_deleted(self) -> None:
        self.save_mock_py(mock_py_content)
        self.file_man.save()
        self.mock_py_path.unlink()
        self.file_man.detect_changes()
        assert len(self.file_man.src_files) == 1
        (s1,) = self.file_man.src_files.values()
        assert s1.state == ContentState.REMOVED

    def test_fileman_detect_new(self) -> None:
        if self.mock_py_path.exists():
            self.mock_py_path.unlink()
        self.file_man.save()
        self.save_mock_py(mock_py_content)
        self.file_man.detect_changes()
        assert len(self.file_man.src_files) == 1
        (s1,) = self.file_man.src_files.values()
        assert s1.state == ContentState.NEW


if __name__ == "__main__":

    pytest.main(sys.argv + ["-s", __file__])
