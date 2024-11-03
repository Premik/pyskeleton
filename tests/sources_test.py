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
from sources import SrcFile, SrcFragment, ContentState
import pytest
import sys


class TestSrcFile:

    description = textwrap.dedent(
        """\
            import foo.bar

            def func():
                pass

            class MyClass:
                
                def m1(self):
                   pass
            """
    )

    @cached_property
    def mock_py(self) -> Path:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".py", mode='w') as f:
            f.write(TestSrcFile.description)
            return Path(f.name)

    @cached_property
    def _src1(self) -> SrcFile:
        return SrcFile(self.mock_py)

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

    def test_save_load_consistency(self) -> None:
        j1 = self.src1.to_json()
        j1_str = json.dumps(j1)
        j2 = json.loads(j1_str)
        src_loaded = SrcFile.of_json(j2)
        j3 = src_loaded.to_json()
        j3_str = json.dumps(j3)

        assert j3_str == j1_str, "The SrcFile object changed after saving and loading"


if __name__ == "__main__":

    pytest.main(sys.argv + ["-s", __file__])
