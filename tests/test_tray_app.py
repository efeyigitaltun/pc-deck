from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from backend import tray_app


class TrayAppLoggingTests(unittest.TestCase):
    def test_uvicorn_config_is_safe_when_standard_streams_are_none(self) -> None:
        redirected_streams = []
        with (
            patch.object(sys, "stdout", None),
            patch.object(sys, "stderr", None),
        ):
            tray_app.configure_standard_streams()
            redirected_streams.extend((sys.stdout, sys.stderr))
            try:
                self.assertIsNotNone(sys.stdout)
                self.assertIsNotNone(sys.stderr)

                config = tray_app.create_uvicorn_config()
                self.assertIsNone(config.log_config)
                config.configure_logging()
            finally:
                for stream in redirected_streams:
                    if stream is not None and not stream.closed:
                        stream.close()


if __name__ == "__main__":
    unittest.main()
