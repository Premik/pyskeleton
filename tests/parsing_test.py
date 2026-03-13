# test_sources.py
import json
import sys
import textwrap
from functools import cached_property
from pathlib import Path

import pytest

from sources import ContentState, FileMan, SrcFile, SrcFragment
from mock_data import mock, mock_py_content_lines_str, MockData, mock_py_content_lines
from parsing import OverviewSection, PythonParser


@pytest.fixture
def t1_path() -> Path:
    return Path(__file__).parent / "T1.py.txt"


@pytest.fixture
def t1_src(t1_path: Path) -> SrcFile:
    return SrcFile(t1_path, FileMan(t1_path.parent))


class TestSection:

    @cached_property
    def sec1(self) -> OverviewSection:
        return OverviewSection(mock.frag1)

    @cached_property
    def pp1(self) -> PythonParser:
        ret = PythonParser(mock.src1)
        ret.script
        return ret

    def test_frag_basic(self) -> None:
        frg = textwrap.dedent(
            """\
            import foo.bar
            
            def func():
                pass"""
        )
        assert self.sec1.frag.content == frg
        assert not self.sec1.content

    def test_parser1(self) -> None:
        p = self.pp1
        p.push_module(p.src.base_name)
        cs = p.current_section
        lines = len(mock_py_content_lines)
        assert p.current_range == (0, lines - 1)
        assert len(p.current_lines) == lines
        # names = [name for name in self.pp1.script.get_names(all_scopes=True)]
        # assert names
        assert cs.out_lines_raw == p.current_lines
        assert cs.frag.start == 0
        assert cs.frag.end == lines - 1

        cut = cs.cut_lines(2, 3)
        assert cut[0] == "def func():"
        assert cut[1] == "    pass"
        assert cs.frag.start == 0
        assert cs.frag.end == lines - 1
        assert len(cs.frag.line_indexes) == lines - 2
        assert cs.out_lines_raw[0] == "import foo.bar"
        assert cs.out_lines_raw[1] == ""
        assert cs.out_lines_raw[2] == None
        assert cs.out_lines_raw[3] == None
        assert cs.out_lines_raw[4] == ""

        assert len(list(cs.out_lines())) == lines - 2
        # assert p.

    def test_parse_t1(self, t1_src: SrcFile) -> None:
        parser = PythonParser(t1_src)
        parser.parse_src()
        assert len(parser.sections) == 1
        assert parser.module_section.name == f"module-{t1_src.base_name}"


if __name__ == "__main__":
    # TestSection().test_parser1()
    # exit(0)
    import logging

    logging.getLogger('faker').setLevel(logging.ERROR)
    print(mock.frag1.content)

    pytest.main(sys.argv + ["-s", __file__])
