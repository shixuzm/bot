"""验证正式包入口可直接导入，且核心类型从规范模块导出。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.core.config import Settings, settings
from bot.domain.models import CapabilityState, ModelMeta, ProviderProfile, ProviderProtocol
from bot.storage.config_repo import ConfigRepository, FILE_MODE as repo_file_mode
from bot.storage.credential_backend import CredentialBackend, CredentialBackendError, EncryptedFileCredentialBackend
from bot.storage.paths import config_dir
from bot.storage.secure_store import DIR_MODE, FILE_MODE, SecureStore


class CanonicalPackageImportTests(unittest.TestCase):
    def test_core_config_exports(self):
        self.assertIsInstance(settings, Settings)

    def test_domain_exports(self):
        self.assertTrue(issubclass(CapabilityState, object))
        self.assertTrue(issubclass(ModelMeta, object))
        self.assertTrue(issubclass(ProviderProfile, object))
        self.assertTrue(issubclass(ProviderProtocol, object))

    def test_storage_exports(self):
        self.assertTrue(issubclass(ConfigRepository, object))
        self.assertTrue(issubclass(CredentialBackend, object))
        self.assertTrue(issubclass(CredentialBackendError, Exception))
        self.assertTrue(issubclass(EncryptedFileCredentialBackend, object))
        self.assertTrue(issubclass(SecureStore, object))
        self.assertTrue(callable(config_dir))
        self.assertEqual(repo_file_mode, FILE_MODE)
        self.assertGreater(DIR_MODE, 0)


if __name__ == "__main__":
    unittest.main()
