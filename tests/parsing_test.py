# test_sources.py
import json
import sys
import textwrap
from functools import cached_property
from pathlib import Path

import pytest

from sources import ContentState, FileMan, SrcFile, SrcFragment
from mock_data import mock, mock_py_content_lines_str, MockData
from parsing import OverviewSection, PythonParser


class TestSection:

    @cached_property
    def sec1(self) -> OverviewSection:
        return OverviewSection(mock.frag1)

    @cached_property
    def pp1(self) -> PythonParser:
        return PythonParser(mock.src1)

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
        self.pp1.push_module()


if __name__ == "__main__":
    import logging

    logging.getLogger('faker').setLevel(logging.ERROR)
    print(mock.frag1.content)

    pytest.main(sys.argv + ["-s", __file__])
