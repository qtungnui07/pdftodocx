"""Cấu hình logging chuẩn cho toàn ứng dụng."""

import logging
import re
import sys

_API_KEY_PATTERN = re.compile(r"(AIza[0-9A-Za-z_\-]{10,})")


class RedactApiKeyFilter(logging.Filter):
    """Che API key nếu vô tình lọt vào log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _API_KEY_PATTERN.sub("[REDACTED]", record.msg)
        if record.args:
            record.args = tuple(
                _API_KEY_PATTERN.sub("[REDACTED]", a) if isinstance(a, str) else a
                for a in record.args
            )
        return True


def setup_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    )
    handler.addFilter(RedactApiKeyFilter())

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
