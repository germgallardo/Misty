"""Unit tests for rotating file and console logging setup."""

import logging
from logging.handlers import RotatingFileHandler

from misty.logging_config import BACKUP_COUNT, MAX_BYTES, setup_logging


def test_setup_logging_creates_rotating_log_file(tmp_path) -> None:
    root_logger = logging.getLogger()
    original_handlers = list(root_logger.handlers)
    original_level = root_logger.level
    try:
        log_file = setup_logging(log_dir=tmp_path)

        assert log_file == tmp_path / "misty.log"
        assert log_file.exists()

        file_handlers = [
            h for h in root_logger.handlers if isinstance(h, RotatingFileHandler)
        ]
        assert len(file_handlers) == 1
        assert file_handlers[0].maxBytes == MAX_BYTES
        assert file_handlers[0].backupCount == BACKUP_COUNT

        assert logging.getLogger("httpx").level == logging.WARNING
        assert logging.getLogger("httpcore").level == logging.WARNING

        test_logger = logging.getLogger("misty.test")
        test_logger.info("hello rotating log")
        for handler in root_logger.handlers:
            handler.flush()

        content = log_file.read_text(encoding="utf-8")
        assert "hello rotating log" in content
    finally:
        for handler in list(root_logger.handlers):
            handler.close()
        root_logger.handlers = original_handlers
        root_logger.setLevel(original_level)
