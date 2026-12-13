"""Run with python -m unittest discover -s scripts."""
import tempfile
from pathlib import Path
import unittest

from setup import prepare, ssl


class SetupTest(unittest.TestCase):
    def test_cloud_readdress_preserves_trust(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = prepare(root, ip="192.0.2.10")
            files = {p: p.read_bytes() for p in (root / "certs").glob("*.pem")}
            second = prepare(root, ip="192.0.2.20")
            for name in ["ZS_ADMIN_TOKEN", "ZS_HMAC_SECRET"]:
                self.assertEqual(first[name], second[name])
            self.assertEqual([p.name for p in files if files[p] != p.read_bytes()], ["proxy.pem"])
            self.assertEqual(second["ZS_GATEWAY_URL"], "https://192.0.2.20:8443")
            directory = root / "certs/gateway"
            self.assertEqual({p.name for p in directory.iterdir()}, {"ca.pem", "proxy.pem", "proxy-key.pem"})
            ssl("verify", "-CAfile", directory / "ca.pem", "-verify_ip", "192.0.2.20", directory / "proxy.pem")
            clone = (directory / "proxy.pem").read_bytes()
            prepare(root)
            self.assertEqual((directory / "proxy.pem").read_bytes(), clone)

    def test_existing_incomplete_pair_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "certs"
            p.mkdir()
            (p / "ca.pem").write_bytes(b"fixture")
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                prepare(Path(tmp))
            self.assertFalse((p / "ca-key.pem").exists())
