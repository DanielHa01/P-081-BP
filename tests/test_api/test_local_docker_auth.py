"""The local Docker network must not change phone authentication safeguards."""

import os
import unittest
from unittest.mock import MagicMock, patch

from src.config import Settings
from src.gsm import phone_auth
from src.gsm.auth import GsmError


class DockerEmulatorTests(unittest.TestCase):
    def test_emulator_uses_server_configured_hostname(self):
        config = Settings(_env_file=None, gsm_auth_emulator_host="auth-emulator")
        response = MagicMock(status=200)
        response.read.return_value = b'{"sessionInfo":"synthetic-session"}'
        connection = MagicMock()
        connection.getresponse.return_value = response
        with patch.object(phone_auth, "get_settings", return_value=config), patch.object(
            phone_auth, "HTTPConnection", return_value=connection
        ) as factory:
            result = phone_auth._call("emulator:demo-gsm08", "sendVerificationCode", {"phoneNumber": "+84900000001"})
        factory.assert_called_once_with("auth-emulator", 9099, timeout=5)
        self.assertEqual(result, {"sessionInfo": "synthetic-session"})
        connection.close.assert_called_once()

    def test_native_development_keeps_loopback_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(Settings(_env_file=None).gsm_auth_emulator_host, "127.0.0.1")

    def test_emulator_rejects_production_and_non_demo_projects(self):
        for environment, project in [("production", "demo-gsm08"), ("development", "real-project")]:
            with self.subTest(environment=environment, project=project):
                config = Settings(_env_file=None, app_env=environment, gsm_phone_auth_mode="EMULATOR",
                                  gsm_firebase_project_id=project, gsm_auth_emulator_host="auth-emulator")
                with patch.object(phone_auth, "get_settings", return_value=config), self.assertRaises(GsmError):
                    phone_auth._provider()


if __name__ == "__main__":
    unittest.main()
