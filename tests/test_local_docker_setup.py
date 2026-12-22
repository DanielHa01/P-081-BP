"""Local setup fills missing values without replacing a teammate's configuration."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from scripts.docker.import_usage import import_usage
from scripts.docker.setup import prepare_env, stage_usage
from scripts.gsm_integration import prepare_fleet


class LocalSetupTests(unittest.TestCase):
    def test_usage_import_keeps_native_history_and_refuses_divergent_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / ".venv/voice-booking/google-usage.jsonl"
            source.parent.mkdir(parents=True)
            source.write_text('{"fixture":1}\n')
            deepseek = root / ".venv/deepseek-nlu-usage.jsonl"
            deepseek.write_text('{"fixture":1}\n')
            stage_usage(root)
            staged = root / ".docker-local/usage"
            target = root / "volume"
            import_usage(staged, target)
            self.assertEqual((target / deepseek.name).read_bytes(), deepseek.read_bytes())
            destination = target / "voice-booking/google-usage.jsonl"
            self.assertEqual(destination.read_bytes(), source.read_bytes())
            with source.open("a") as stream:
                stream.write('{"fixture":2}\n')
            stage_usage(root)
            import_usage(staged, target)
            self.assertEqual(destination.read_bytes(), source.read_bytes())
            with destination.open("a") as stream:
                stream.write('{"fixture":3}\n')
            import_usage(staged, target)
            self.assertEqual(len(destination.read_text().splitlines()), 3)
            if os.name == "posix":
                self.assertEqual((root / ".docker-local").stat().st_mode & 0o777, 0o700)
            self.assertTrue(staged.stat().st_mode & 0o005 == 0o005)
            self.assertTrue((staged / "voice-booking/google-usage.jsonl").stat().st_mode & 0o004)
            source.write_text('{"different":1}\n')
            stage_usage(root)
            with self.assertRaisesRegex(ValueError, "differ"):
                import_usage(staged, target)
            self.assertEqual(len(destination.read_text().splitlines()), 3)

    def test_root_setup_assigns_new_env_to_checkout_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env.example").write_text("GSM_PG_PASSWORD=\n")
            owner = root.stat()
            with patch("os.geteuid", return_value=0, create=True), patch("os.chown", create=True) as chown:
                prepare_env(root)
            chown.assert_called_once_with(root / ".env", owner.st_uid, owner.st_gid)

    def test_explicit_fleet_top_up_accepts_local_compose_but_not_production(self):
        config = SimpleNamespace(app_env="development", database_url="postgresql://postgres/gsm08",
                                 catalog_region="HANOI")
        connection = MagicMock()
        connection.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = {"n": 4}
        with patch.object(prepare_fleet, "get_settings", return_value=config), patch.object(
            prepare_fleet, "connect", connection
        ):
            prepare_fleet.main()
            connection.assert_called_once()
            config.app_env = "production"
            with self.assertRaises(ValueError):
                prepare_fleet.main()

    def test_setup_preserves_credentials_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "frontend").mkdir()
            original = "# keep me\nDATABASE_URL=postgresql://existing/db\nDEEPSEEK_API_KEY=existing-key\nGSM_JWT_SECRET=existing-secret\nGSM_PG_PASSWORD=\n"
            (root / ".env").write_text(original)
            (root / "frontend/.env.local").write_text("VITE_VIETMAP_TILEMAP_KEY=public-tile-fixture\nVIETMAP_API_KEY=not-copied\n")
            prepare_env(root)
            first = (root / ".env").read_text()
            self.assertIn("# keep me\nDATABASE_URL=postgresql://existing/db\nDEEPSEEK_API_KEY=existing-key\n", first)
            self.assertIn("GSM_JWT_SECRET=existing-secret\n", first)
            self.assertIn("VITE_VIETMAP_TILEMAP_KEY=public-tile-fixture\n", first)
            self.assertNotIn("not-copied", first)
            self.assertNotIn("GSM_PG_PASSWORD=\n", first)
            self.assertIn("GSM_SEED_CUSTOMER_EMAIL=customer@example.test\n", first)
            self.assertIn("GSM_SEED_OPERATOR_PASSWORD=", first)
            self.assertIn(f"GSM_RUNTIME_UID={root.stat().st_uid or 1000}\n", first)
            prepare_env(root)
            self.assertEqual((root / ".env").read_text(), first)

    def test_setup_creates_private_env_from_example(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env.example").write_text("GSM_JWT_SECRET=\nGSM_PG_PASSWORD=\nVIETMAP_API_KEY=\n")
            prepare_env(root)
            if os.name == "posix":
                self.assertEqual((root / ".env").stat().st_mode & 0o777, 0o600)
            text = (root / ".env").read_text()
            self.assertNotIn("GSM_JWT_SECRET=\n", text)
            self.assertIn("VIETMAP_API_KEY=\n", text)


if __name__ == "__main__":
    unittest.main()
