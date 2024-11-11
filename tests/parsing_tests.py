# test_sources.py
import json
import sys
import textwrap
from functools import cached_property
from pathlib import Path

import pytest

from sources import ContentState, FileMan, SrcFile, SrcFragment
from mock_data import mock, mock_py_content, MockData
from parsing import OverviewSection


class TestSection:

    @cached_property
    def sec1(self) -> OverviewSection:
        return OverviewSection(mock.frag1)

    def test_save_load_consistency(self) -> None:
        assert self.sec1.content == ""


if __name__ == "__main__":

    pytest.main(sys.argv + ["-s", __file__])
