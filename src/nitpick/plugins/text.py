"""Text files."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from marshmallow import Schema, ValidationError, validates_schema
from marshmallow.orderedset import OrderedSet

from nitpick import fields
from nitpick.plugins import hookimpl
from nitpick.plugins.base import NitpickPlugin
from nitpick.schemas import help_message
from nitpick.violations import Fuss, ViolationEnum

if TYPE_CHECKING:
    from collections.abc import Iterator

    from nitpick.plugins.info import FileInfo

TEXT_FILE_RTFD_PAGE = "plugins.html#text-files"
KEY_CONTAINS = "contains"


class TextItemSchema(Schema):
    """Validation schema for the object inside ``contains``."""

    error_messages = {"unknown": help_message("Unknown configuration", TEXT_FILE_RTFD_PAGE)}  # noqa: RUF012
    line = fields.NonEmptyString()
    lines = fields.NonEmptyString()
    block = fields.NonEmptyString()

    @validates_schema
    def check_rule(self, data, **_kwargs) -> None:
        """Each item describes one line, a group of lines or a block."""
        if len(data) != 1:
            msg = "Set exactly one of line, lines or block."
            raise ValidationError(msg)


class TextSchema(Schema):
    """Validation schema for the text file TOML configuration."""

    error_messages = {"unknown": help_message("Unknown configuration", TEXT_FILE_RTFD_PAGE)}  # noqa: RUF012
    contains = fields.List(fields.Nested(TextItemSchema))


class Violations(ViolationEnum):
    """Violations for this plugin."""

    MISSING_LINES = (352, " has missing lines:")


class TextPlugin(NitpickPlugin):
    """Enforce configuration on text files.

    To check if `some.txt` file contains the lines `abc` and `def` (in any order):

    ```toml
    [["some.txt".contains]]
    line = "abc"

    [["some.txt".contains]]
    line = "def"
    ```

    Use `lines` for several independent lines in one rule. Blank lines in this
    setting are ignored. Use `block` for consecutive lines that must match in
    order, including indentation and any blank lines within the block. Separate
    blocks can appear in any order.

    ```toml
    [["requirements.txt".contains]]
    lines = '''
    black
    flake8
    '''

    [["example.txt".contains]]
    block = '''
    first
      second
    '''
    ```

    Set exactly one of `line`, `lines` or `block` per `contains` entry.
    """

    identify_tags: ClassVar = {"text"}
    validation_schema = TextSchema

    #: All other files are also text files, and they already have a suggested content message
    # TODO: refactor: rethink the whole schema validation and remove this attribute
    skip_empty_suggestion = True

    violation_base_code = 350

    def _expected_lines(self) -> Iterator[str]:
        for rule in self.expected_config.get(KEY_CONTAINS, []):
            if "lines" in rule:
                yield from (line for line in rule["lines"].splitlines() if line.strip())
            elif "block" in rule:
                yield "\n".join(rule["block"].splitlines())
            else:
                yield rule["line"]

    @property
    def initial_contents(self) -> str:
        """Suggest the initial content for this missing file."""
        return "\n".join(self._expected_lines())

    def enforce_rules(self) -> Iterator[Fuss]:
        """Enforce rules for missing lines."""
        expected = OrderedSet(self._expected_lines())
        contents = self.file_path.read_text()
        actual = OrderedSet(contents.split("\n"))
        # Match whole lines at both ends, including at the beginning or end of a file.
        padded = "\n" + contents.removesuffix("\n") + "\n"
        missing = [item for item in expected - actual if "\n" not in item or f"\n{item}\n" not in padded]
        if missing:
            yield self.reporter.make_fuss(Violations.MISSING_LINES, "\n".join(sorted(missing)))


@hookimpl
def plugin_class() -> type[NitpickPlugin]:
    """Handle text files."""
    return TextPlugin


@hookimpl
def can_handle(info: FileInfo) -> type[NitpickPlugin] | None:
    """Handle text files."""
    if TextPlugin.identify_tags & info.tags:
        return TextPlugin
    return None
