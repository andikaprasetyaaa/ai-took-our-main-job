"""Android ADB feed adapter and UIAutomator XML parser."""

from .controller import (
    AndroidAdbFeedAdapter,
    SubprocessAdbRunner,
    validate_serial,
)
from .ui_parser import (
    Bounds,
    ParsedFeedScreen,
    parse_bounds,
    parse_ui_dump,
)

__all__ = [
    "AndroidAdbFeedAdapter",
    "Bounds",
    "ParsedFeedScreen",
    "SubprocessAdbRunner",
    "parse_bounds",
    "parse_ui_dump",
    "validate_serial",
]
