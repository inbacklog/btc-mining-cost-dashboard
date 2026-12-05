import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests

import build_pages as pages
import app


def response(status, content=b""):
    result = requests.Response()
    result.status_code = status
    result._content = content
    return result


class DownloadTests(unittest.TestCase):
    @patch("build_pages.time.sleep")
    @patch("build_pages.requests.get")
    def test_recovers_from_handshake_timeout_and_service_error(self, get, sleep):
        get.side_effect = [requests.ReadTimeout(), response(503), response(200, b"runtime")]
        self.assertEqual(pages.download("https://example.test/asset"), b"runtime")
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 4])

    @patch("build_pages.time.sleep")
    @patch("build_pages.requests.get")
    def test_persistent_timeout_fails_after_four_attempts(self, get, sleep):
        get.side_effect = requests.ReadTimeout()
        with self.assertRaises(requests.ReadTimeout):
            pages.download("https://example.test/asset")
        self.assertEqual(get.call_count, 4)
        self.assertEqual(sleep.call_count, 3)

    @patch("build_pages.time.sleep")
    @patch("build_pages.requests.get")
    def test_missing_asset_is_not_retried(self, get, sleep):
        get.return_value = response(404)
        with self.assertRaises(requests.HTTPError):
            pages.download("https://example.test/asset")
        sleep.assert_not_called()


class DailyBuildTests(unittest.TestCase):
    def test_revision_changes_for_new_mining_data_even_on_the_same_date(self):
        with TemporaryDirectory() as tmp:
            price, mining = (Path(tmp) / name for name in ("price.csv", "mining.csv"))
            price.write_bytes(b"time,close\n2026-12-05,50000\n")
            mining.write_bytes(b"time,cost\n2026-12-04,50001\n")
            initial = pages.snapshot_revision([price, mining])
            self.assertEqual(pages.snapshot_revision([mining, price]), initial)
            mining.write_bytes(b"time,cost\n2026-12-04,50002\n")
            self.assertNotEqual(pages.snapshot_revision([price, mining]), initial)

    @patch("app.requests.get")
    def test_published_revision_is_in_price_and_mining_requests(self, get):
        get.return_value = response(200, b"time,close\n2026-12-05,50000\n")
        for name in ("BTC-USD-1d", "mining"):
            result = app.read_pages_snapshot(name, None, "revision-b")
            self.assertEqual(result.time.iloc[0].day, 5)
            self.assertEqual(get.call_args.kwargs["params"], {"v": "revision-b"})

    @patch("build_pages.OUTPUT")
    @patch("build_pages.shutil.copyfile")
    @patch("build_pages.copy_autorefresh")
    @patch("build_pages.write_snapshots")
    @patch("build_pages.download", side_effect=AssertionError("runtime network access"))
    def test_daily_build_refreshes_data_without_runtime_downloads(self, download, snapshots, component, copy, output):
        pages.build("dashboard")
        snapshots.assert_called_once_with()
        component.assert_called_once_with()
        copy.assert_called_once_with(pages.ROOT / "app.py", output / "app.py")
        download.assert_not_called()
