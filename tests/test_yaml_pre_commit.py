"""Test .pre-commit-config.yaml."""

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


def test_repeated_hook_ids_from_separate_styles(tmp_path):
    """A hook from a second style can be in another block or share the first one."""
    project = ProjectMock(tmp_path).pyproject_toml("""
        [tool.nitpick]
        style = ["source.toml", "docs.toml"]
        """)
    project.named_style(
        "source",
        """
        [[".pre-commit-config.yaml".repos]]
        repo = "local"
        hooks = [{id = "lint", files = "src"}, {id = "lint", files = "tests"}]
        """,
    ).named_style(
        "docs",
        """
        [[".pre-commit-config.yaml".repos]]
        repo = "local"
        hooks = [{id = "lint", files = "docs"}]
        """,
    )
    project.pre_commit("""
        repos:
          - repo: local
            hooks:
              - id: lint
                files: tests
              - id: lint
                files: src
          - repo: local
            hooks:
              - id: lint
                files: docs
        """).api_check().assert_violations()
    project.pre_commit("""
        repos:
          - repo: local
            hooks:
              - id: lint
                files: docs
              - id: lint
                files: src
              - id: lint
                files: tests
        """).api_check().assert_violations()


def test_fix_repeated_hook_ids(tmp_path):
    """Reserve matches before fixing a stale hook and adding a missing occurrence."""
    project = (
        ProjectMock(tmp_path)
        .style("""
        [[".pre-commit-config.yaml".repos]]
        repo = "local"
        hooks = [{id = "check", files = "a"}, {id = "check", files = "b"}, {id = "check", files = "c"}]
        """)
        .pre_commit("""
        repos:
          - repo: local
            hooks:
              - id: check
                files: b  # already correct
              - id: check
                files: outdated
                verbose: true
              - id: other
        """)
    )
    project.api_fix().assert_file_contents(
        PRE_COMMIT_CONFIG_YAML,
        """
        repos:
          - repo: local
            hooks:
              - id: check
                files: b  # already correct
              - id: check
                files: a
                verbose: true
              - id: other
              - id: check
                files: c
        """,
    )
    project.api_check().assert_violations().api_fix().assert_violations()


def test_same_hook_id_in_different_repos(tmp_path):
    """The same ID in another repo should not receive this fix."""
    project = (
        ProjectMock(tmp_path)
        .style("""
        [[".pre-commit-config.yaml".repos]]
        repo = "second"
        hooks = [{id = "lint", files = "docs"}]
        """)
        .pre_commit("""
        repos:
          - repo: first
            hooks:
              - id: lint
                files: src
          - repo: second
            hooks:
              - id: lint
                files: old
        """)
    )
    project.api_fix().assert_file_contents(
        PRE_COMMIT_CONFIG_YAML,
        """
        repos:
          - repo: first
            hooks:
              - id: lint
                files: src
          - repo: second
            hooks:
              - id: lint
                files: docs
        """,
    ).api_check().assert_violations()


def test_specific_hook_can_match_after_an_id_only_rule(tmp_path):
    """The general rule can use either hook, but only one has the required files."""
    ProjectMock(tmp_path).style("""
        [[".pre-commit-config.yaml".repos]]
        repo = "local"
        hooks = [{id = "check"}, {id = "check", files = "docs"}]
        """).pre_commit(
        """
        repos:
          - repo: local
            hooks:
              - id: check
                files: docs
              - id: check
                files: src
        """
    ).api_check().assert_violations()
