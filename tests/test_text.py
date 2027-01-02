"""Text file tests."""

import pytest

from nitpick.constants import READ_THE_DOCS_URL
from nitpick.plugins.text import TextItemSchema
from nitpick.violations import Fuss
from tests.helpers import NBSP, SUGGESTION_BEGIN, SUGGESTION_END, ProjectMock


def test_suggest_initial_contents(tmp_path):
    """Suggest initial contents for a text file."""
    ProjectMock(tmp_path).style("""
        [["requirements.txt".contains]]
        # File contains this exact line anywhere
        line = "sphinx>=1.3.0"

        [["requirements.txt".contains]]
        line = "some-package==1.0.0"
        """).api_check_then_fix(
        Fuss(
            False,
            "requirements.txt",
            351,
            " was not found. Create it with this content:",
            """
            sphinx>=1.3.0
            some-package==1.0.0
            """,
        )
    )


def test_text_configuration(tmp_path):
    """Test configuration for text files."""
    # pylint: disable=line-too-long
    ProjectMock(tmp_path).style("""
        [["abc.txt".contains]]
        invalid = "key"
        line = ["it", "should", "be", "a", "string"]

        ["def.txt".contains]
        should_be = "inside an array"

        ["ghi.txt".whatever]
        wrong = "everything"
        """).flake8().assert_errors_contain(
        f"""
        NIP001 File nitpick-style.toml has an incorrect style. Invalid config:{SUGGESTION_BEGIN}
        "abc.txt".contains.0.invalid: Unknown configuration. See {READ_THE_DOCS_URL}plugins.html#text-files.
        "abc.txt".contains.0.line: Not a valid string.
        "def.txt".contains: Not a valid list.
        "ghi.txt".whatever: Unknown configuration. See {READ_THE_DOCS_URL}plugins.html#text-files.{SUGGESTION_END}
        """,
        1,
    )


def test_text_file_contains_line(tmp_path):
    """Test if the text file contains a line."""
    ProjectMock(tmp_path).style("""
        [["my.txt".contains]]
        line = "qqq"
        [["my.txt".contains]]
        line = "abc"
        [["my.txt".contains]]
        line = "www"
        """).save_file("my.txt", "def\nghi\nwww").api_check_then_fix(
        Fuss(
            False,
            "my.txt",
            352,
            " has missing lines:",
            """
            abc
            qqq
            """,
        )
    )


def test_yaml_file_as_text(tmp_path):
    """A YAML file is also a text file, so it could be checked with the text plugin."""
    ProjectMock(tmp_path).style("""
        [[".gitlab-ci.yml".contains]]
        line = "    - mypy -p ims --junit-xml report-mypy.xml"
        """).save_file(".gitlab-ci.yml", "def\nghi\nwww").api_check_then_fix(
        Fuss(
            False, ".gitlab-ci.yml", 352, " has missing lines:", f"{NBSP * 4}- mypy -p ims --junit-xml report-mypy.xml"
        )
    )


def test_lines_in_any_order_and_separate_blocks(tmp_path):
    """Allow unrelated lines between independent entries and reverse the order of whole blocks."""
    project = ProjectMock(tmp_path).style(
        '[["notes.txt".contains]]\nlines = "last\\n   \\nfirst"\n'
        '[["notes.txt".contains]]\nblock = "one\\n\\n  two\\n"\n'
        '[["notes.txt".contains]]\nblock = "three\\nfour"\n'
        '[["notes.txt".contains]]\nline = "middle"'
    )
    project.save_file("notes.txt", "three\nfour\nfirst\nmiddle\nlast\none\n\n  two").api_check().assert_violations()


@pytest.mark.parametrize("text", ["B\nA", "A\nextra\nB", "prefix A\nB", "A\nB suffix", "A\n B", "A\n\nB"])
def test_block_requires_a_contiguous_full_line_match(tmp_path, text):
    """Reject missing blocks even when their individual lines are present."""
    ProjectMock(tmp_path).style('[["notes.txt".contains]]\nblock = "A\\nB"').save_file(
        "notes.txt", text
    ).api_check_then_fix(Fuss(False, "notes.txt", 352, " has missing lines:", "A\nB"))


def test_lines_only_report_missing_entries(tmp_path):
    """Ignore blank lines but keep the same output as separate line rules."""
    ProjectMock(tmp_path).style('[["notes.txt".contains]]\nlines = "z\\nx\\n\\ny"').save_file(
        "notes.txt", "x\ny"
    ).api_check_then_fix(Fuss(False, "notes.txt", 352, " has missing lines:", "z"))


def test_initial_contents_preserve_block_spacing(tmp_path):
    """Preserve blank lines in a block when suggesting a new file."""
    ProjectMock(tmp_path).style(
        '[["notes.txt".contains]]\nlines = "x\\n\\ny"\n[["notes.txt".contains]]\nblock = "a\\n\\nb\\n"'
    ).api_check_then_fix(Fuss(False, "notes.txt", 351, " was not found. Create it with this content:", "x\ny\na\n\nb"))


@pytest.mark.parametrize("rule", [{}, {"line": "a", "block": "b"}, {"lines": "  "}, {"block": ""}])
def test_validate_text_rules(rule):
    """Reject ambiguous and empty rules before reading any files."""
    assert TextItemSchema().validate(rule)
