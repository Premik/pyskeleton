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


@dataclass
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
    def src1(self) -> SrcFile:
        p = NamedTemporaryFile(delete=False)
        return SrcFile(Path(p.name))

    @cached_property
    def frag1(self) -> SrcFragment:
        return SrcFragment(self.src1, [0, 1, 2, 3])

    @cached_property
    def frag2(self) -> SrcFragment:
        return SrcFragment(self.src1, [4, 5])

    def __post_init__(self) -> None:
        self.src1.fragments.append(self.frag1)
        self.src1.fragments.append(self.frag2)

    def test_save_load_consistency(self) -> None:
        j1 = self.src1.to_json()
        j1_str = json.dumps(j1)
        print(j1_str)
