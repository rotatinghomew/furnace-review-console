from http.client import RemoteDisconnected
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.request import Request, urlopen

from record_peer import create_peer


class RecordPeerTest(unittest.TestCase):
    def test_receipt_is_available_after_disconnected_write(self):
        with TemporaryDirectory() as directory, create_peer(0, Path(directory) / "log.db") as peer:
            thread = Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{peer.server_port}"
            try:
                payload = {"id": "wire-107", "payload": {"comment": "联调意见"}}
                request = Request(url + "/records", json.dumps(payload).encode(), {"X-Lab-Reply": "drop"})
                with self.assertRaises(RemoteDisconnected):
                    urlopen(request, timeout=2)
                with urlopen(url + "/receipts/wire-107", timeout=2) as response:
                    self.assertEqual(json.load(response)["payload"], payload["payload"])
            finally:
                peer.shutdown()
                thread.join()
