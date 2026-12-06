"""验证 Storage 正式包入口与旧导入兼容入口指向同一实现。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bot.storage.config_repo import ConfigRepository as CanonicalConfigRepository, FILE_MODE as canonical_repo_file_mode
from bot.storage.credential_backend import (
    CredentialBackend as CanonicalCredentialBackend,
    CredentialBackendError as CanonicalCredentialBackendError,
    EncryptedFileCredentialBackend as CanonicalEncryptedFileCredentialBackend,
)
from bot.storage.paths import config_dir as canonical_config_dir
from bot.storage.secure_store import DIR_MODE as canonical_dir_mode, FILE_MODE as canonical_secure_file_mode, SecureStore as CanonicalSecureStore

from config_repo import ConfigRepository, FILE_MODE as legacy_repo_file_mode
from credential_backend import (
    CredentialBackend,
    CredentialBackendError,
    EncryptedFileCredentialBackend,
)
from paths import config_dir
from secure_store import DIR_MODE as legacy_dir_mode, FILE_MODE as legacy_secure_file_mode, SecureStore


class StorageImportCompatibilityTests(unittest.TestCase):
    def test_legacy_and_canonical_imports_share_implementations(self):
        self.assertIs(ConfigRepository, CanonicalConfigRepository)
        self.assertIs(CredentialBackend, CanonicalCredentialBackend)
        self.assertIs(CredentialBackendError, CanonicalCredentialBackendError)
        self.assertIs(EncryptedFileCredentialBackend, CanonicalEncryptedFileCredentialBackend)
        self.assertIs(SecureStore, CanonicalSecureStore)
        self.assertEqual(config_dir, canonical_config_dir)
        self.assertEqual(legacy_repo_file_mode, canonical_repo_file_mode)
        self.assertEqual(legacy_secure_file_mode, canonical_secure_file_mode)
        self.assertEqual(legacy_dir_mode, canonical_dir_mode)


if __name__ == "__main__":
    unittest.main()
