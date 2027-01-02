"""Test .pre-commit-config.yaml."""

import pytest

from nitpick.constants import PRE_COMMIT_CONFIG_YAML
from nitpick.plugins.yaml import YamlPlugin
from nitpick.violations import Fuss, SharedViolations
from tests.helpers import ProjectMock


def test_repo_should_be_added_not_replaced(tmp_path, datadir):
    """Test a pre-commit repo being added to the list and not replacing an existing repo in the same position."""
    ProjectMock(tmp_path).save_file(PRE_COMMIT_CONFIG_YAML, datadir / "uk-actual.yaml").style(
        datadir / "uk-default.toml"
    ).api_check_then_fix(
        Fuss(
            True,
            PRE_COMMIT_CONFIG_YAML,
            YamlPlugin.violation_base_code + SharedViolations.MISSING_VALUES.code,
            " has missing values:",
            """
            repos:
              - repo: https://github.com/myint/autoflake
                hooks:
                  - id: autoflake
                    args:
                      - --in-place
                      - --remove-all-unused-imports
                      - --remove-unused-variables
                      - --remove-duplicate-keys
                      - --ignore-init-module-imports
            """,
        ),
    ).assert_file_contents(
        PRE_COMMIT_CONFIG_YAML, datadir / "uk-default-expected.yaml"
    ).api_check().assert_violations()


def test_overriding_list_key_with_empty_string_restores_default_behaviour(tmp_path, datadir):
    """Test overriding the default list key with nothing.

    The default behaviour will be restored, and the new element will be appended to the end of the list.
    """
    ProjectMock(tmp_path).save_file(PRE_COMMIT_CONFIG_YAML, datadir / "uk-actual.yaml").style(
        datadir / "uk-empty.toml"
    ).api_check_then_fix(
        Fuss(
            True,
            PRE_COMMIT_CONFIG_YAML,
            368,
            " has missing values:",
            """
            repos:
              - repo: https://github.com/myint/autoflake
                hooks:
                  - id: autoflake
                    args:
                      - --in-place
                      - --remove-all-unused-imports
                      - --remove-unused-variables
                      - --remove-duplicate-keys
                      - --ignore-init-module-imports
            """,
        ),
    ).assert_file_contents(
        PRE_COMMIT_CONFIG_YAML, datadir / "uk-empty-expected.yaml"
    ).api_check().assert_violations()


def test_use_another_attribute_as_unique_key(tmp_path, datadir):
    """Test overriding the default unique key with some other field."""
    ProjectMock(tmp_path).save_file(PRE_COMMIT_CONFIG_YAML, datadir / "uk-actual.yaml").style(
        datadir / "uk-override.toml"
    ).api_check_then_fix(
        Fuss(
            True,
            PRE_COMMIT_CONFIG_YAML,
            368,
            " has missing values:",
            """
            repos:
              - repo: https://github.com/psf/black
                rev: 21.12b0
                hooks:
                  - id: autoflake
                    args:
                      - --wrong-id-for-the-black-repo
                      - --wont-be-validated-by-nitpick
            """,
        )
    ).assert_file_contents(
        PRE_COMMIT_CONFIG_YAML, datadir / "uk-override-expected.yaml"
    ).api_check().assert_violations()


def test_repo_with_missing_key_value_pairs(tmp_path, datadir):
    """Test a repo (nested dict) with missing key/value pairs."""
    ProjectMock(tmp_path).save_file(PRE_COMMIT_CONFIG_YAML, datadir / "hook-args.yaml").style(
        datadir / "hook-args-add.toml"
    ).api_check_then_fix(
        Fuss(
            True,
            PRE_COMMIT_CONFIG_YAML,
            368,
            " has missing values:",
            """
            repos:
              - repo: https://github.com/pre-commit/pygrep-hooks
                hooks:
                  - id: python-no-eval
                    args:
                      - --first
                      - --second
                    another: value
                    last: key
            """,
        )
    ).assert_file_contents(
        PRE_COMMIT_CONFIG_YAML, datadir / "hook-args-add.yaml"
    ).api_check().assert_violations()


@pytest.mark.parametrize(
    ("dependencies", "message"),
    [
        (
            "flake8-isort, flake8-mypy, flake8-polyfill",
            " Remove extra entries ('flake8-mypy') from additional_dependencies for hook 'flake8'. Use this:",
        ),
        (
            "flake8-mypy, flake8-isort, yesqa, flake8-polyfill",
            " Remove extra entries ('flake8-mypy', 'yesqa') from additional_dependencies for hook 'flake8'. Use this:",
        ),
        ("flake8-polyfill, flake8-isort", " has missing values:"),
        ("flake8-isort", " has missing values:"),
        ("flake8-isort, flake8-mypy", " has missing values:"),
        ("flake8-isort, flake8-mypy, yesqa", " has missing values:"),
        ("flake8-isort, flake8-polyfill", None),
        ("flake8-isort, flake8-polyfill, yesqa", None),
    ],
)
def test_hook_dependency_changes(tmp_path, dependencies, message):
    """Suggest removal only when the existing hook has all required dependencies and extra entries."""
    project = (
        ProjectMock(tmp_path)
        .style("""
        [[".pre-commit-config.yaml".repos]]
        repo = "local"
        [[".pre-commit-config.yaml".repos.hooks]]
        id = "flake8"
        additional_dependencies = ["flake8-isort", "flake8-polyfill"]
        """)
        .pre_commit(f"""
        repos:
          - repo: local
            hooks:
              - id: flake8
                additional_dependencies: [{dependencies}]
        """)
    )
    if message is None:
        original = project.read_file(PRE_COMMIT_CONFIG_YAML)
        project.api_check().assert_violations().api_fix().assert_violations()
        assert project.read_file(PRE_COMMIT_CONFIG_YAML) == original
        return

    expected = """
        repos:
          - repo: local
            hooks:
              - id: flake8
                additional_dependencies:
                  - flake8-isort
                  - flake8-polyfill
        """
    project.api_check_then_fix(Fuss(True, PRE_COMMIT_CONFIG_YAML, 368, message, expected)).assert_file_contents(
        PRE_COMMIT_CONFIG_YAML, expected
    ).api_check().assert_violations()


def test_repo_with_different_key_value_pairs(tmp_path, datadir):
    """Test a nested dict with different key/value pairs, e.g.: different args or dependencies."""
    ProjectMock(tmp_path).save_file(PRE_COMMIT_CONFIG_YAML, datadir / "hook-args.yaml").style(
        datadir / "hook-args-change.toml"
    ).api_check_then_fix(
        Fuss(
            True,
            PRE_COMMIT_CONFIG_YAML,
            368,
            " has missing values:",
            """
            repos:
              - repo: https://github.com/psf/black
                hooks:
                  - id: black
                    args:
                      - --safe
                      - --custom
                      - --loud
              - repo: https://github.com/asottile/blacken-docs
                hooks:
                  - id: blacken-docs
                    additional_dependencies:
                      - black==22.1
            """,
        )
    ).assert_file_contents(
        PRE_COMMIT_CONFIG_YAML, datadir / "hook-args-change.yaml"
    ).api_check().assert_violations()
