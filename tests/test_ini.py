"""Test INI files."""

from configparser import ConfigParser, ParsingError
from unittest import mock

import pytest
from configupdater import ConfigUpdater

from nitpick.constants import EDITOR_CONFIG, PYTHON_SETUP_CFG
from nitpick.core import Project, ToolNitpickSectionSchema
from nitpick.plugins.info import FileInfo
from nitpick.plugins.ini import IniPlugin, Violations
from nitpick.violations import Fuss, SharedViolations
from tests.helpers import ProjectMock


def test_ini_file_type_override(tmp_path):
    """Use INI rules for both an absent file and an existing one with a non-standard name."""
    project = ProjectMock(tmp_path).pyproject_toml(
        '[tool.nitpick]\nstyle = "nitpick-style.toml"\n[tool.nitpick.file-types]\n".importlinter" = "ini"'
    )
    project.style('[".importlinter".importlinter]\nroot_package = "sample"')
    expected = "[importlinter]\nroot_package = sample\n"
    project.api_fix().assert_file_contents(".importlinter", expected)
    project.save_file(".importlinter", "[importlinter]\nroot_package = old\n")
    project.api_fix().assert_file_contents(".importlinter", expected).api_check().assert_violations()
    project.cli_run()
    project.flake8().assert_no_errors()
    project.flake8(offline=True).assert_no_errors()


def test_file_type_override_is_scoped_to_one_path_and_project(tmp_path):
    """Keep automatic detection for other paths and other projects."""
    project = Project(tmp_path)
    project.file_types = {"config.json": "ini"}
    assert FileInfo.create(project, "config.json").tags == {"ini"}
    assert "json" in FileInfo.create(project, "sub/config.json").tags
    assert "json" in FileInfo.create(Project(tmp_path), "config.json").tags


@pytest.mark.parametrize("mapping", [{"": "ini"}, {"file": "unknown"}, {"file": ["ini"]}])
def test_validate_file_types(mapping):
    """Reject invalid file type mappings when reading project configuration."""
    assert "file-types" in ToolNitpickSectionSchema().validate({"file-types": mapping})


def test_setup_cfg_has_no_configuration(tmp_path):
    """File should not be deleted unless explicitly asked."""
    ProjectMock(tmp_path).style("").setup_cfg("").api_check_then_fix()


def test_comma_separated_keys_on_style_file(tmp_path):
    """Comma separated keys on the style file."""
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["food.eat", "food.drink"]

        ["{PYTHON_SETUP_CFG}".food]
        eat = "salt,ham,eggs"
        drink = "water,bier,wine"
        """).setup_cfg(
        """
        [food]
        eat = spam,eggs,cheese
        drink =   wine , bier , water
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'eat' key. Include those values:",
            """
            [food]
            eat = (...),ham,salt
            """,
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [food]
        eat = spam,eggs,cheese,ham,salt
        drink =   wine , bier , water
        """,
    )


def test_flake8_comma_separated_values(tmp_path):
    """Write a TOML array as CSV and keep local Flake8 values when adding missing names."""
    project = ProjectMock(tmp_path).style("""
        [nitpick.files.".flake8"]
        comma_separated_values = ["flake8.ignore-names"]

        [".flake8".flake8]
        ignore-names = ["closeEvent", "paintEvent"]
        """)
    project.api_fix().assert_file_contents(".flake8", "[flake8]\nignore-names = closeEvent,paintEvent\n")
    project.save_file(".flake8", "[flake8]\nignore-names = localName,closeEvent").api_check_then_fix(
        Fuss(
            True,
            ".flake8",
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'ignore-names' key. Include those values:",
            "[flake8]\nignore-names = (...),paintEvent",
        )
    ).assert_file_contents(".flake8", "[flake8]\nignore-names = localName,closeEvent,paintEvent\n")
    project.cli_run()
    project.flake8().assert_no_errors()
    project.flake8(offline=True).assert_no_errors()


def test_suggest_initial_contents(tmp_path):
    """Suggest contents when INI files do not exist."""
    expected_setup_cfg = """
        [flake8]
        max-line-length = 120

        [isort]
        line_length = 120

        [mypy]
        ignore_missing_imports = True
    """
    expected_generic_ini = """
        [your-section]
        your_string = value
        your_number = 123
    """
    expected_editor_config = """
        [*]
        end_of_line = lf
        insert_final_newline = True
    """
    ProjectMock(tmp_path).style(f"""
        ["{PYTHON_SETUP_CFG}".mypy]
        ignore_missing_imports = true

        ["{PYTHON_SETUP_CFG}".isort]
        line_length = 120

        ["{PYTHON_SETUP_CFG}".flake8]
        max-line-length = 120

        ["generic.ini".your-section]
        your_string = "value"
        your_number = 123

        ["{EDITOR_CONFIG}"."*"]
        end_of_line = "lf"
        insert_final_newline = true
        """).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            SharedViolations.CREATE_FILE_WITH_SUGGESTION.code + IniPlugin.violation_base_code,
            " was not found. Create it with this content:",
            expected_setup_cfg,
        ),
        Fuss(
            True,
            "generic.ini",
            SharedViolations.CREATE_FILE_WITH_SUGGESTION.code + IniPlugin.violation_base_code,
            " was not found. Create it with this content:",
            expected_generic_ini,
        ),
        Fuss(
            True,
            EDITOR_CONFIG,
            SharedViolations.CREATE_FILE_WITH_SUGGESTION.code + IniPlugin.violation_base_code,
            " was not found. Create it with this content:",
            expected_editor_config,
        ),
    ).assert_file_contents(
        PYTHON_SETUP_CFG, expected_setup_cfg, "generic.ini", expected_generic_ini, EDITOR_CONFIG, expected_editor_config
    )


def test_missing_sections(tmp_path):
    """Test missing sections."""
    ProjectMock(tmp_path).setup_cfg("""
        [mypy]
        ignore_missing_imports = true
        """).style(
        f"""
        ["{PYTHON_SETUP_CFG}".mypy]
        ignore_missing_imports = true

        ["{PYTHON_SETUP_CFG}".isort]
        line_length = 120

        ["{PYTHON_SETUP_CFG}".flake8]
        max-line-length = 120
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_SECTIONS.code,
            " has some missing sections. Use this:",
            """
            [flake8]
            max-line-length = 120

            [isort]
            line_length = 120
            """,
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [mypy]
        ignore_missing_imports = true

        [flake8]
        max-line-length = 120

        [isort]
        line_length = 120
        """,
    )


def test_missing_different_values(tmp_path):
    """Test different and missing keys/values."""
    ProjectMock(tmp_path).setup_cfg("""
        [mypy]
        # Line comment with hash (inline comments are not supported)
        ignore_missing_imports = true

        [isort]
        line_length = 30
        name = John
        [flake8]
        ; Line comment with semicolon
        xxx = "aaa"
        """).style(
        f"""
        ["{PYTHON_SETUP_CFG}".mypy]
        ignore_missing_imports = true

        ["{PYTHON_SETUP_CFG}".isort]
        line_length = 110
        name = "Mary"

        ["{PYTHON_SETUP_CFG}".flake8]
        max-line-length = 112
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.OPTION_HAS_DIFFERENT_VALUE.code,
            ": [isort]line_length is 30 but it should be like this:",
            """
            [isort]
            line_length = 110
            """,
        ),
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_OPTION.code,
            ": section [flake8] has some missing key/value pairs. Use this:",
            """
            [flake8]
            max-line-length = 112
            """,
        ),
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.OPTION_HAS_DIFFERENT_VALUE.code,
            ": [isort]name is John but it should be like this:",
            """
            [isort]
            name = Mary
            """,
        ),
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [mypy]
        # Line comment with hash (inline comments are not supported)
        ignore_missing_imports = true

        [isort]
        line_length = 110
        name = Mary
        [flake8]
        ; Line comment with semicolon
        xxx = "aaa"
        max-line-length = 112
        """,
    )


def test_missing_different_values_editorconfig_with_root(tmp_path, datadir):
    """Test different and missing keys/values for .editorconfig with root values."""
    ProjectMock(tmp_path).save_file(EDITOR_CONFIG, datadir / "2-actual-editorconfig.ini").style(
        datadir / "2-style.toml"
    ).api_check_then_fix(
        Fuss(True, EDITOR_CONFIG, 327, ": root is false but it should be:", "root = True"),
        Fuss(
            True,
            EDITOR_CONFIG,
            Violations.OPTION_HAS_DIFFERENT_VALUE.code,
            ": [*]end_of_line is cr but it should be like this:",
            """
            [*]
            end_of_line = lf
            """,
        ),
        Fuss(
            True,
            EDITOR_CONFIG,
            Violations.OPTION_HAS_DIFFERENT_VALUE.code,
            ": [*]insert_final_newline is false but it should be like this:",
            """
            [*]
            insert_final_newline = True
            """,
        ),
        Fuss(
            True,
            EDITOR_CONFIG,
            Violations.OPTION_HAS_DIFFERENT_VALUE.code,
            ": [*]tab_width is 2 but it should be like this:",
            """
            [*]
            tab_width = 4
            """,
        ),
        Fuss(
            True,
            EDITOR_CONFIG,
            Violations.MISSING_OPTION.code,
            ": section [*.{js,json}] has some missing key/value pairs. Use this:",
            """
            [*.{js,json}]
            indent_size = 2
            """,
        ),
        Fuss(
            True,
            EDITOR_CONFIG,
            Violations.TOP_SECTION_MISSING_OPTION.code,
            ": top section has missing options. Use this:",
            """
            missing = value
            another_missing = 100
            """,
        ),
    ).assert_file_contents(
        EDITOR_CONFIG, datadir / "2-expected-editorconfig.ini"
    )


def test_invalid_configuration_comma_separated_values(tmp_path):
    """Test an invalid configuration for comma_separated_values."""
    ProjectMock(tmp_path).style(f"""
        ["{PYTHON_SETUP_CFG}".flake8]
        max-line-length = 85
        max-complexity = 12
        ignore = "D100,D101,D102,D103,D104,D105,D106,D107,D202,E203,W503"
        select = "E241,C,E,F,W,B,B9"

        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore", "flake8.exclude"]
        """).api_check().assert_violations(
        Fuss(
            False,
            PYTHON_SETUP_CFG,
            321,
            " was not found. Create it with this content:",
            """
            [flake8]
            max-line-length = 85
            max-complexity = 12
            ignore = D100,D101,D102,D103,D104,D105,D106,D107,D202,E203,W503
            select = E241,C,E,F,W,B,B9
            """,
        )
    )


def test_invalid_section_dot_fields(tmp_path):
    """Test invalid section/field pairs."""
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["no_dot", "multiple.dots.here", ".filed_only", "section_only."]
        """).setup_cfg("").api_check().assert_violations(
        Fuss(
            False,
            "nitpick-style.toml",
            1,
            " has an incorrect style. Invalid config:",
            f"""
            nitpick.files."{PYTHON_SETUP_CFG}".comma_separated_values.0: Dot is missing. Use <section_name>.<field_name>
            nitpick.files."{PYTHON_SETUP_CFG}".comma_separated_values.1: There's more than one dot. Use <section_name>.<field_name>
            nitpick.files."{PYTHON_SETUP_CFG}".comma_separated_values.2: Empty section name. Use <section_name>.<field_name>
            nitpick.files."{PYTHON_SETUP_CFG}".comma_separated_values.3: Empty field name. Use <section_name>.<field_name>
            """,
        )
    )


def test_invalid_sections_comma_separated_values(tmp_path):
    """Test invalid sections on comma_separated_values."""
    ProjectMock(tmp_path).style(f"""
        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "W503,E203,FI58,PT003,C408"
        exclude = "venv*,**/migrations/"
        per-file-ignores = "tests/**.py:FI18,setup.py:FI18"

        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore", "flake8.exclude", "falek8.per-file-ignores", "aaa.invalid-section"]
        """).setup_cfg(
        """
        [flake8]
        exclude = venv*,**/migrations/
        ignore = W503,E203,FI12,FI15,FI16,FI17,FI18,FI50,FI51,FI53,FI54,FI55,FI58,PT003,C408
        per-file-ignores = tests/**.py:FI18,setup.py:FI18,tests/**.py:BZ01
        """
    ).api_check_then_fix(
        Fuss(False, PYTHON_SETUP_CFG, 325, ": invalid sections on comma_separated_values:", "aaa, falek8")
    )


def test_multiline_comment(tmp_path, datadir):
    """Test file with multiline comments should not raise a configparser.ParsingError."""
    ProjectMock(tmp_path).style(f"""
        ["{PYTHON_SETUP_CFG}".flake8]
        new = "value"
        """).setup_cfg(datadir / "3-actual-setup.cfg").api_fix().assert_violations(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            324,
            ": section [flake8] has some missing key/value pairs. Use this:",
            """
            [flake8]
            new = value
            """,
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG, datadir / "3-expected-setup.cfg"
    )


def test_duplicated_option(tmp_path):
    """Test a violation is raised if a file has a duplicated option."""
    original_file = """
        [abc]
        easy = 123
        easy = as sunday morning
        """
    project = ProjectMock(tmp_path)
    project.style(f"""
        ["{PYTHON_SETUP_CFG}".abc]
        hard = "as a rock"
        """).setup_cfg(original_file).api_fix().assert_violations(
        Fuss(
            False,
            PYTHON_SETUP_CFG,
            Violations.PARSING_ERROR.code,
            f": parsing error (DuplicateOptionError): While reading from {project.path_for(PYTHON_SETUP_CFG)!r} "
            f"[line  3]: option 'easy' in section 'abc' already exists",
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG, original_file
    )


@mock.patch.object(ConfigUpdater, "update_file")
def test_simulate_parsing_error_when_saving(update_file, tmp_path):
    """Simulate a parsing error when saving an INI file."""
    update_file.side_effect = ParsingError(source="simulating a captured error")

    original_file = """
        [flake8]
        existing = value
        """
    ProjectMock(tmp_path).style(f"""
        ["{PYTHON_SETUP_CFG}".flake8]
        new = "value"
        """).setup_cfg(original_file).api_fix().assert_violations(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            324,
            ": section [flake8] has some missing key/value pairs. Use this:",
            """
            [flake8]
            new = value
            """,
        ),
        Fuss(
            False,
            PYTHON_SETUP_CFG,
            Violations.PARSING_ERROR.code,
            ": parsing error (ParsingError): Source contains parsing errors: 'simulating a captured error'",
        ),
    ).assert_file_contents(
        PYTHON_SETUP_CFG, original_file
    )


def test_generic_ini_with_missing_header(tmp_path):
    """A generic .ini with a missing header should raise a violation."""
    expected_generic_ini = """
        this_key_is_invalid = for a generic .ini (it should always have a section)

        [your-section]
        your_number = 200
        your_string = value
    """
    project = ProjectMock(tmp_path)
    project.save_file("generic.ini", expected_generic_ini).style("""
        ["generic.ini".your-section]
        your_string = "value"
        your_number = 100
        """).api_check_then_fix(
        Fuss(
            False,
            "generic.ini",
            Violations.PARSING_ERROR.code,
            ": parsing error (MissingSectionHeaderError): File contains no section headers.\n"
            f"file: {project.path_for('generic.ini')!r}, line: 1\n"
            "'this_key_is_invalid = for a generic .ini (it should always have a section)\\n'",
        )
    ).assert_file_contents(
        "generic.ini", expected_generic_ini
    )


def test_add_options_with_multiple_trailing_spaces(tmp_path):
    """Test that adding options works correctly when there are multiple trailing spaces.

    This is a regression test for the NotAttachedError bug that occurred when
    trying to detach multiple consecutive Space blocks.
    """
    ProjectMock(tmp_path).setup_cfg("""
        [flake8]
        max-line-length = 100


        """).style(
        f"""
        ["{PYTHON_SETUP_CFG}".flake8]
        max-line-length = 100
        max-complexity = 10
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_OPTION.code,
            ": section [flake8] has some missing key/value pairs. Use this:",
            """
            [flake8]
            max-complexity = 10
            """,
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [flake8]
        max-line-length = 100
        max-complexity = 10
        """,
    )


@pytest.mark.parametrize(
    ("original", "required", "missing", "fixed"),
    [
        (
            "  items =\n    A,\n    # hidden, C, note\n    B",
            "A,B,C",
            "C",
            "  items =\n    A,\n    # hidden, C, note\n    B,\n    C",
        ),
        (
            "items:  red,\n    # original\n    blue",
            "red,blue,#fff,;sep",
            "#fff,;sep",
            "items:  red,\n    # original\n    blue,#fff,;sep",
        ),
        (
            "  items =\n    red,\n    # original\n    blue,",
            "red,blue,#fff,;sep",
            "#fff,;sep",
            "  items =\n    red,\n    # original\n    blue,#fff,;sep,",
        ),
        ("  items =\n    ; original", "#fff,;sep", "#fff,;sep", "  items = #fff,;sep\n    ; original"),
        ("  items:A\n    B", "A,B", "A,B", "  items:A\n    B,\n    A,\n    B"),
        ("  items=red", "red,blue", "blue", "  items=red,blue"),
        (
            "    items = A\n  # first\n    # second",
            "A,C",
            "C",
            "    items = A,\n  # first\n    # second\n        C",
        ),
    ],
)
def test_comma_separated_values_round_trip(tmp_path, original, required, missing, fixed):
    """Keep indented sibling options and literal values readable by ConfigParser across repeated fixes."""
    sibling = "  other = keep" if original.startswith(" ") else "other = keep"
    project = ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["s.items"]

        ["{PYTHON_SETUP_CFG}".s]
        items = "{required}"
        """).setup_cfg(f"[s]\n{original}\n{sibling}\n")
    project.api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'items' key. Include those values:",
            f"[s]\nitems = (...),{missing}",
        )
    )

    path = tmp_path / PYTHON_SETUP_CFG
    parser = ConfigParser(interpolation=None)
    parser.read(path)
    assert parser["s"]["other"] == "keep"
    assert set(required.split(",")) <= {item.strip() for item in parser["s"]["items"].split(",")}
    assert path.read_text() == f"[s]\n{fixed}\n{sibling}\n"
    first_fix = path.read_bytes()
    project.api_check_then_fix()
    assert path.read_bytes() == first_fix


@pytest.mark.parametrize("required", ["C", "#fff"])
def test_comma_separated_values_ambiguous_sibling(tmp_path, required):
    """A less-indented comment can cause ConfigUpdater to include a sibling in the option."""
    original = "[s]\n    items = A\n  # comment\n    other = keep\n"
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["s.items"]

        ["{PYTHON_SETUP_CFG}".s]
        items = "{required}"
        """).setup_cfg(original).api_check_then_fix(
        Fuss(
            False,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'items' key. Include those values:",
            f"[s]\nitems = (...),{required}",
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG, original
    )


def test_comma_separated_values_multiline_item(tmp_path):
    """A newline inside a required item must not introduce a new INI option."""
    original = "[s]\nitems = A, B\nother = keep\n"
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["s.items"]

        ["{PYTHON_SETUP_CFG}".s]
        items = "A\\nB"
        """).setup_cfg(original).api_check_then_fix(
        Fuss(
            False,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'items' key. Include those values:",
            "[s]\nitems = (...),A\nB",
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG, original
    )


def test_comma_separated_values_with_comments(tmp_path):
    """Ignore comment lines in multiline comma-separated values (issue #484)."""
    original_setup_cfg = """
        [flake8]
        # Disable some pydocstyle checks:
        ignore =
          D100,
          D104,
          D106,
          D401,
          X100,
          # It's more obvious if a line starts from an operator, than it ends with it.
          W503,
          # W504,
          RST303,
          RST304,
          DAR103,
          DAR203,
        """
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore"]

        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "D100,D104,D401,W503,RST303,RST304,DAR103,DAR203"
        """).setup_cfg(original_setup_cfg).api_check_then_fix().assert_file_contents(
        PYTHON_SETUP_CFG, original_setup_cfg
    )


def test_comma_separated_values_comment_positions_and_prefixes(tmp_path):
    """Ignore `#` and `;` full-line comments regardless of indentation or position."""
    original_setup_cfg = """
        [flake8]
        ignore =
          # Indented hash comment before first value, with comma
          D100,
        # Column-0 hash comment, with comma
          W503,
        ; Column-0 semicolon comment, with comma
          D104,
          ; Indented semicolon comment, with comma
          D401,

          # Comment after blank line
          RST303
          # Trailing indented comment, with comma
        exclude = .git,
          # Comment after value on key line
          __pycache__,
          ; Semicolon comment before last value
          .venv
        [theme]
        colors = #fff, #000
        """
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore", "flake8.exclude", "theme.colors"]

        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "D100,D104,D401,W503,RST303"
        exclude = ".git,__pycache__,.venv"

        ["{PYTHON_SETUP_CFG}".theme]
        colors = "#fff,#000"
        """).setup_cfg(original_setup_cfg).api_check_then_fix().assert_file_contents(
        PYTHON_SETUP_CFG, original_setup_cfg
    )


def test_comma_separated_values_commented_out_value_is_missing(tmp_path):
    """Commented-out values are not treated as present and autofix preserves comments."""
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore"]

        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "D100,D104,E203,W503"
        """).setup_cfg(
        """
        [flake8]
        ignore =
          D100,
          # W503, W504 are handled differently
          ; E203,
          D104,
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'ignore' key. Include those values:",
            """
            [flake8]
            ignore = (...),E203,W503
            """,
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [flake8]
        ignore =
          D100,
          # W503, W504 are handled differently
          ; E203,
          D104,
          E203,
          W503,
        """,
    ).api_check().assert_violations()


def test_comma_separated_values_autofix_multiline_edge_cases(tmp_path):
    """Autofix multiline CSV options cleanly across trailing comments, col-0 comments, and comment-only lists."""
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore", "flake8.select", "flake8.exclude"]

        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "D100,W503,E203"
        select = "C,E,F"
        exclude = ".git,build"
        """).setup_cfg(
        """
        [flake8]
        ignore =
            D100,
            # Middle comment, with comma
            W503
            # Trailing comment after last value
        select =
          C,
        # Column-0 comment in middle
          E,
        exclude =
          # Only a comment so far
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'ignore' key. Include those values:",
            """
            [flake8]
            ignore = (...),E203
            """,
        ),
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'select' key. Include those values:",
            """
            [flake8]
            select = (...),F
            """,
        ),
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'exclude' key. Include those values:",
            """
            [flake8]
            exclude = (...),.git,build
            """,
        ),
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [flake8]
        ignore =
            D100,
            # Middle comment, with comma
            W503,
            # Trailing comment after last value
            E203
        select =
          C,
        # Column-0 comment in middle
          E,
          F,
        exclude =
          # Only a comment so far
          .git,
          build
        """,
    ).api_check().assert_violations()


def test_comma_separated_values_inline_comments_not_stripped(tmp_path):
    """Inline comments remain part of the INI value, matching ConfigParser and ConfigUpdater defaults."""
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore"]

        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "D100,W503"
        """).setup_cfg(
        """
        [flake8]
        ignore =
          D100, # inline note after comma
          W503 # inline note attached to value
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'ignore' key. Include those values:",
            """
            [flake8]
            ignore = (...),W503
            """,
        )
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [flake8]
        ignore =
          D100, # inline note after comma
          W503 # inline note attached to value,
          W503
        """,
    ).api_check().assert_violations()


def test_comma_separated_values_empty_and_trailing_comma_autofix(tmp_path):
    """Autofix handles empty CSV options, single-line trailing commas, and blank lines before trailing comments."""
    ProjectMock(tmp_path).style(f"""
        [nitpick.files."{PYTHON_SETUP_CFG}"]
        comma_separated_values = ["flake8.ignore", "flake8.exclude", "flake8.select"]

        ["{PYTHON_SETUP_CFG}".flake8]
        ignore = "D100,W503"
        exclude = ".git,build"
        select = "C,E,F"
        """).setup_cfg(
        """
        [flake8]
        ignore =
        exclude = .git,
        select =
          C,

          # trailing comment after blank line
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'ignore' key. Include those values:",
            """
            [flake8]
            ignore = (...),D100,W503
            """,
        ),
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'exclude' key. Include those values:",
            """
            [flake8]
            exclude = (...),build
            """,
        ),
        Fuss(
            True,
            PYTHON_SETUP_CFG,
            Violations.MISSING_VALUES_IN_LIST.code,
            " has missing values in the 'select' key. Include those values:",
            """
            [flake8]
            select = (...),E,F
            """,
        ),
    ).assert_file_contents(
        PYTHON_SETUP_CFG,
        """
        [flake8]
        ignore = D100,W503
        exclude = .git,build
        select =
          C,

          # trailing comment after blank line
          E,
          F,
        """,
    ).api_check().assert_violations()
