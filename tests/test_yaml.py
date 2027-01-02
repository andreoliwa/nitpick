"""YAML tests."""

import warnings

import pytest

from nitpick.core import ToolNitpickSectionSchema
from nitpick.plugins.yaml import YamlPlugin
from nitpick.violations import Fuss, SharedViolations
from tests.helpers import ProjectMock, filter_desired_warning


@pytest.mark.parametrize("document_start", ["", "---\n"])
def test_fix_preserves_yaml_document_start(tmp_path, document_start):
    """Preserve the document start marker when fixing a YAML file."""
    filename = "settings.yaml"
    project = ProjectMock(tmp_path).save_file(filename, f"{document_start}enabled: false")
    project.style(f'["{filename}"]\nenabled = true').api_fix(filename)
    assert project.read_file(filename) == f"{document_start}enabled: true\n"


def test_falsy_values(tmp_path):
    """Compare and autofix falsy values and bool/int mismatches in YAML files."""
    filename = "foo.yaml"
    project = (
        ProjectMock(tmp_path)
        .save_file(
            filename,
            """
            boolean_true: false
            boolean_false: true
            zero_int: 1
            zero_float: 1.5
            empty_string: does not match
            int_for_bool: 0
            bool_for_int: false
            already_false: false
            scalar_for_list: false
            scalar_for_dict: false
            typed_list:
              - 0
              - 'False'
            steps:
              - name: lint
                continue_on_error: 0
            """,
        )
        .style(f"""
            ["{filename}"]
            boolean_true = true
            boolean_false = false
            zero_int = 0
            zero_float = 0.0
            empty_string = ""
            int_for_bool = false
            bool_for_int = 0
            already_false = false
            scalar_for_list = ["a"]
            typed_list = [false]

            ["{filename}".__list_keys]
            steps = "name"

            ["{filename}".scalar_for_dict]
            enabled = false

            [["{filename}".steps]]
            name = "lint"
            continue_on_error = false
            """)
    )
    project.api_check_then_fix(
        Fuss(
            True,
            filename,
            SharedViolations.DIFFERENT_VALUES.code + YamlPlugin.violation_base_code,
            " has different values. Use this:",
            """
            boolean_true: true
            boolean_false: false
            zero_int: 0
            zero_float: 0.0
            empty_string: ''
            int_for_bool: false
            bool_for_int: 0
            scalar_for_list:
              - a
            """,
        ),
        Fuss(
            True,
            filename,
            SharedViolations.MISSING_VALUES.code + YamlPlugin.violation_base_code,
            " has missing values:",
            """
            typed_list:
              - false
            scalar_for_dict:
              enabled: false
            steps:
              - name: lint
                continue_on_error: false
            """,
        ),
    ).assert_file_contents(
        filename,
        """
        boolean_true: true
        boolean_false: false
        zero_int: 0
        zero_float: 0.0
        empty_string: ''
        int_for_bool: false
        bool_for_int: 0
        already_false: false
        scalar_for_list:
          - a
        scalar_for_dict:
          enabled: false
        typed_list:
          - 0
          - 'False'
          - false
        steps:
          - name: lint
            continue_on_error: false
        """,
    )
    project.api_check().assert_violations()


def test_suggest_initial_contents(tmp_path, datadir):
    """Suggest contents when YAML files do not exist."""
    filename = ".github/workflows/python.yaml"
    expected_yaml = (datadir / "new-expected.yaml").read_text()
    ProjectMock(tmp_path).style(datadir / "new-desired.toml").api_check_then_fix(
        Fuss(
            True,
            filename,
            SharedViolations.CREATE_FILE_WITH_SUGGESTION.code + YamlPlugin.violation_base_code,
            " was not found. Create it with this content:",
            expected_yaml,
        )
    ).assert_file_contents(filename, expected_yaml).api_check().assert_violations()


def test_tab_width_for_new_yaml(tmp_path):
    """Indent the preview and the fix like Prettier with tabWidth=4."""
    filename = ".pre-commit-config.yaml"
    project = ProjectMock(tmp_path).pyproject_toml('[tool.nitpick]\nstyle = "nitpick-style.toml"\ntab-width = 4')
    expected = "repos:\n    - repo: local\n      hooks:\n          - id: sample\n"
    project.style(
        f'[["{filename}".repos]]\nrepo = "local"\n[["{filename}".repos.hooks]]\nid = "sample"'
    ).api_check_then_fix(
        Fuss(
            True,
            filename,
            SharedViolations.CREATE_FILE_WITH_SUGGESTION.code + YamlPlugin.violation_base_code,
            " was not found. Create it with this content:",
            expected,
        )
    ).assert_file_contents(
        filename, expected
    ).api_check().assert_violations()


def test_tab_width_for_existing_yaml(tmp_path):
    """Keep the document marker and quoted strings while applying an actual fix."""
    filename = "settings.yaml"
    project = ProjectMock(tmp_path).pyproject_toml('[tool.nitpick]\nstyle = "nitpick-style.toml"\ntab-width = 4')
    project.save_file(filename, '---\nroot:\n  name: "sample"\n  enabled: false\n')
    project.style(f'["{filename}".root]\nenabled = true').api_fix(filename)
    expected = '---\nroot:\n    name: "sample"\n    enabled: true\n'
    assert project.read_file(filename) == expected
    project.api_fix(filename).assert_violations()
    assert project.read_file(filename) == expected


@pytest.mark.parametrize("width", [0, -1, 10, True, "4", 2.5])
def test_reject_invalid_tab_width(width):
    """YAML block scalar indentation indicators are single digits from 1 to 9."""
    assert "tab-width" in ToolNitpickSectionSchema().validate({"tab-width": width})


def test_missing_different_values(tmp_path, datadir):
    """Test different and missing values on any YAML."""
    filename = "me/deep/rooted.yaml"
    project = ProjectMock(tmp_path).save_file(filename, datadir / "existing-actual.yaml")
    project.style(datadir / "existing-desired.toml").api_check_then_fix(
        Fuss(
            True,
            filename,
            369,
            " has different values. Use this:",
            """
            python:
              version: '3.9'
            """,
        ),
        Fuss(
            True,
            filename,
            368,
            " has missing values:",
            """
            python:
              install:
                - extra_requirements:
                    - some
                    - nice
                    - package
            root_key:
              a_dict:
                - c: '3.1'
                - b: 2
                - a: string value
              a_nested:
                list:
                  - 0
                  - 2
                  - 1
                int: 10
            mixed:
              - lets:
                  ruin: this
                  with:
                    - weird
                    - '1'
                    - crap
              - second item: also a dict
            """,
        ),
    ).assert_file_contents(filename, datadir / "existing-expected.yaml")
    project.api_check().assert_violations()


def test_repos_yaml_key_deprecated(tmp_path, shared_datadir):
    """Test the deprecated "repos.yaml" key in the old style."""
    with warnings.catch_warnings(record=True) as captured:
        # Cause all warnings to always be triggered.
        warnings.simplefilter("always")

        ProjectMock(tmp_path).style(shared_datadir / "pre-commit-config-with-old-repos-yaml-key.toml").pre_commit("""
            repos:
              - repo: not checked yet
                hooks:
                  - id: my-hook
            """).api_check().assert_violations()

        filtered = filter_desired_warning(
            captured,
            "The repos.yaml key is not supported anymore. Check the documentation and please update your YAML styles",
        )
        assert len(filtered) == 1
        assert issubclass(filtered[-1].category, DeprecationWarning)


def test_objects_are_compared_by_hash_on_list_of_dicts_and_new_ones_are_added(tmp_path, datadir):
    """Test list of dicts: by default, objects are compared by hash and new ones are added."""
    filename = "some/nice/config.yaml"
    project = ProjectMock(tmp_path).save_file(filename, datadir / "multiple-lists.yaml")
    project.style(datadir / "list-by-hash-desired.toml").api_check_then_fix(
        Fuss(
            True,
            filename,
            368,
            " has missing values:",
            """
            my:
              list:
                with:
                  dicts:
                    - age: 35
                      name: Silly
            """,
        ),
    ).assert_file_contents(filename, datadir / "list-by-hash-expected.yaml")
    project.api_check().assert_violations()


def test_maximum_two_level_nesting_on_lists_using_jmes_expression_as_list_key_fails(tmp_path, datadir):
    """Test a maximum of two-level nesting on lists.

    Using a JMES expression as a list key will fail.

    Keys must have a maximum of 2 level for now: parent and nested keys.
    """
    filename = "an/arbitrary/file.yaml"
    project = ProjectMock(tmp_path).save_file(filename, datadir / "multiple-lists.yaml")
    project.style(datadir / "jmes-list-key-desired.toml").api_check_then_fix(
        Fuss(
            True,
            filename,
            368,
            " has missing values:",
            """
            my:
              list:
                with:
                  dicts:
                    - name: Will
                      age: 50
            root:
              - country: ENG
                regions:
                  - region: West Midlands
                    cities:
                      - city: Birmingham
                        people:
                          - name: Ann
                            age: 27
                            from: Liverpool
            """,
        ),
    ).assert_file_contents(filename, datadir / "jmes-list-key-expected.yaml")
    project.api_check().assert_violations()
