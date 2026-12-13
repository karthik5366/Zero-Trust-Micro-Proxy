"""Offline tests for the cloud updater. No AWS call is made."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

spec = spec_from_file_location("zs_ec2", Path(__file__).resolve().parents[1] / "deploy/ec2.py")
cloud = module_from_spec(spec)
spec.loader.exec_module(cloud)


class AddressRefresh(unittest.TestCase):
    def test_metadata_first_and_operator_mismatch(self):
        with patch.object(cloud, "metadata", side_effect=["fixture", "1.1.1.1"]) as meta:
            self.assertEqual(cloud.current_ip(None), "1.1.1.1")
            self.assertEqual(meta.call_args_list[1].args[2]["X-aws-ec2-metadata-token"], "fixture")
        with patch.object(cloud, "metadata", side_effect=["fixture", "1.1.1.1"]):
            with self.assertRaises(RuntimeError):
                cloud.current_ip("8.8.8.8")

    def test_explicit_fallback_only(self):
        with patch.object(cloud, "metadata", side_effect=OSError()):
            self.assertEqual(cloud.current_ip("1.1.1.1"), "1.1.1.1")
            with self.assertRaises(RuntimeError):
                cloud.current_ip(None)
            with self.assertRaises(ValueError):
                cloud.current_ip("127.0.0.1")

    def test_refuse_damaged_or_existing_pki(self):
        with TemporaryDirectory() as tmp, patch.object(cloud, "ROOT", Path(tmp)):
            with self.assertRaises(RuntimeError):
                cloud.preflight(False, False)
            (Path(tmp) / ".env").write_text("ZS_ADMIN_TOKEN=fixture\n")
            with self.assertRaises(RuntimeError):
                cloud.preflight(True, False)
