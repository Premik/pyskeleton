# test_sources.py
import json
import sys
import textwrap
from functools import cached_property
from pathlib import Path

import pytest

from sources import ContentState, FileMan, SrcFile, SrcFragment
from mock_data import mock, mock_py_content, MockData


class TestSrcFile:

    def test_save_load_consistency(self) -> None:
        mock.save_mock_py(mock_py_content)
        j1 = mock.src1.to_json()
        j1_str = json.dumps(j1)
        j2 = json.loads(j1_str)
        src_loaded = SrcFile.of_json(j2, mock._file_man)
        j3 = src_loaded.to_json()
        j3_str = json.dumps(j3)
        assert j3_str == j1_str, "The SrcFile object changed after saving and loading"

    def test_fileman_detect_unchanged(self) -> None:
        mock.save_mock_py(mock_py_content)
        mock.file_man.save()
        mock.file_man.detect_changes()
        assert len(mock.file_man.src_files) == 1
        (s1,) = mock.file_man.src_files.values()
        assert s1.state == ContentState.UNCHANGED

    def test_fileman_detect_changed(self) -> None:
        mock.save_mock_py(mock_py_content)
        mock.file_man.save()
        mock.save_mock_py(mock_py_content.replace("m1", "m1_renamed"))
        mock.file_man.detect_changes()
        assert len(mock.file_man.src_files) == 1
        (s1,) = mock.file_man.src_files.values()
        assert s1.state == ContentState.CHANGED

    def test_fileman_detect_deleted(self) -> None:
        mock.save_mock_py(mock_py_content)
        mock.file_man.save()
        mock.mock_py_path.unlink()
        mock.file_man.detect_changes()
        assert len(mock.file_man.src_files) == 1
        (s1,) = mock.file_man.src_files.values()
        assert s1.state == ContentState.REMOVED

    def test_fileman_detect_new(self) -> None:
        mock = MockData()
        if mock.mock_py_path.exists():
            mock.mock_py_path.unlink()
        mock.file_man.save()
        mock.save_mock_py(mock_py_content)
        mock.file_man.detect_changes()
        assert len(mock.file_man.src_files) == 1
        (s1,) = mock.file_man.src_files.values()
        assert s1.state == ContentState.NEW


if __name__ == "__main__":
    import logging

    logging.getLogger('faker').setLevel(logging.ERROR)
    pytest.main(sys.argv + ["-s", __file__])
