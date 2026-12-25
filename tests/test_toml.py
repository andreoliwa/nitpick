"""TOML tests."""

from nitpick.constants import PYTHON_PYPROJECT_TOML
from nitpick.plugins.toml import TomlPlugin
from nitpick.violations import Fuss, SharedViolations
from tests.helpers import ProjectMock


def test_pyproject_has_no_configuration(tmp_path):
    """File should not be deleted unless explicitly asked."""
    ProjectMock(tmp_path).style("").pyproject_toml("").api_check_then_fix()


def test_pyproject_toml_file_present(tmp_path):
    """Suggest poetry init when pyproject.toml does not exist."""
    ProjectMock(tmp_path, pyproject_toml=False).style("""
        [nitpick.files.present]
        "pyproject.toml" = "Do something"
        """).api_check_then_fix(Fuss(False, PYTHON_PYPROJECT_TOML, 103, " should exist: Do something")).cli_run(
        f"{PYTHON_PYPROJECT_TOML}:1: NIP103  should exist: Do something", violations=1
    )


def test_suggest_initial_contents(tmp_path):
    """Suggest contents when TOML files do not exist."""
    filename = "my.toml"
    expected_toml = """
        [section]
        key = "value"
        number = 10
        list = [ "a", "b", "c",]
    """
    ProjectMock(tmp_path).style(f"""
        ["{filename}".section]
        key = "value"
        number = 10
        list = ["a", "b", "c"]
        """).api_check_then_fix(
        Fuss(
            True,
            filename,
            SharedViolations.CREATE_FILE_WITH_SUGGESTION.code + TomlPlugin.violation_base_code,
            " was not found. Create it with this content:",
            expected_toml,
        )
    ).assert_file_contents(
        filename, expected_toml
    )


def test_missing_different_values_pyproject_toml(tmp_path):
    """Test missing and different values on pyproject.toml."""
    ProjectMock(tmp_path).style("""
        ["pyproject.toml".something]
        yada = "after"

        ["pyproject.toml".tool]
        missing = "value"

        ["pyproject.toml".config]
        list = ["a", "b", "c"]
        """).pyproject_toml(
        """
        [something]
        x = 1  # comment for x
        yada = "before"  # comment for yada yada
        abc = "123" # comment for abc

        [config]
        list = ["a", "b"] # comment for list
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_PYPROJECT_TOML,
            319,
            " has different values. Use this:",
            """
            [something]
            yada = "after"
            """,
        ),
        Fuss(
            True,
            PYTHON_PYPROJECT_TOML,
            318,
            " has missing values:",
            """
            [tool]
            missing = "value"

            [config]
            list = [ "c",]
            """,
        ),
    ).assert_file_contents(
        PYTHON_PYPROJECT_TOML,
        """
        [something]
        x = 1  # comment for x
        yada = "after"  # comment for yada yada
        abc = "123" # comment for abc

        [config]
        list = ["a", "b", "c"] # comment for list

        [tool]
        missing = "value"
        """,
    )


def test_missing_different_values_any_toml(tmp_path):
    """Test different and missing keys/values on any TOML."""
    filename = "any.toml"
    ProjectMock(tmp_path).save_file(
        filename,
        """
        [section]
        # Line comment
        key = "original value"
        """,
    ).style(
        f"""
        ["{filename}".section]
        key = "new value"
        number = 5
        list = ["a", "b", "c"]
        """
    ).api_check_then_fix(
        Fuss(
            True,
            filename,
            TomlPlugin.violation_base_code + SharedViolations.DIFFERENT_VALUES.code,
            " has different values. Use this:",
            """
            [section]
            key = "new value"
            """,
        ),
        Fuss(
            True,
            filename,
            TomlPlugin.violation_base_code + SharedViolations.MISSING_VALUES.code,
            " has missing values:",
            """
            [section]
            number = 5
            list = [ "a", "b", "c",]
            """,
        ),
    ).assert_file_contents(
        filename,
        """
        [section]
        # Line comment
        key = "new value"
        number = 5
        list = ["a", "b", "c"]
        """,
    )


def test_falsy_values(tmp_path):
    """Compare and autofix falsy values and bool/int mismatches in TOML files."""
    ProjectMock(tmp_path).style("""
        ["pyproject.toml".tool.mypy]
        allow_redefinition = false
        check_untyped_defs = false
        zero_int = 0
        zero_float = 0.0
        empty_string = ""
        int_for_bool = false
        bool_for_int = 0

        ["pyproject.toml".tool.other]
        enabled = false
        """).pyproject_toml(
        """
        [tool]
        other = false

        [tool.mypy]
        allow_redefinition = false
        check_untyped_defs = true  # keep comment
        zero_int = 1
        zero_float = 2.5
        empty_string = "non-empty"
        int_for_bool = 0
        bool_for_int = false
        """
    ).api_check_then_fix(
        Fuss(
            True,
            PYTHON_PYPROJECT_TOML,
            TomlPlugin.violation_base_code + SharedViolations.DIFFERENT_VALUES.code,
            " has different values. Use this:",
            """
            [tool.mypy]
            check_untyped_defs = false
            zero_int = 0
            zero_float = 0.0
            empty_string = ""
            int_for_bool = false
            bool_for_int = 0
            """,
        ),
        Fuss(
            True,
            PYTHON_PYPROJECT_TOML,
            TomlPlugin.violation_base_code + SharedViolations.MISSING_VALUES.code,
            " has missing values:",
            """
            [tool.other]
            enabled = false
            """,
        ),
    ).assert_file_contents(
        PYTHON_PYPROJECT_TOML,
        """
        [tool]

        [tool.other]
        enabled = false

        [tool.mypy]
        allow_redefinition = false
        check_untyped_defs = false  # keep comment
        zero_int = 0
        zero_float = 0.0
        empty_string = ""
        int_for_bool = false
        bool_for_int = 0
        """,
    ).api_check().assert_violations()
