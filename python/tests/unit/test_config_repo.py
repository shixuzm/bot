import json
import sys
from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.storage.config_repo import ConfigRepository
from bot.domain.models import ModelMeta, ProviderProfile, ProviderProtocol
from providers.credentials import ProviderCredentials


def profile(name="Provider"):
    return ProviderProfile(
        name=name,
        protocol=ProviderProtocol.OPENAI_CHAT,
        base_url="https://example.test/v1",
    )


class ConfigRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.repo = ConfigRepository(config_path=root / "config", cache_path=root / "cache")

    def tearDown(self):
        self.temp.cleanup()

    def test_round_trip_and_secret_not_plaintext(self):
        item = profile()
        credentials = ProviderCredentials(
            api_key="api-secret",
            headers={"X-Test": "header-secret"},
        )
        self.repo.save_profile(item, credentials=credentials)
        stored_profile = self.repo.get_profile(item.id)
        self.assertFalse(hasattr(stored_profile, "headers"))
        self.assertNotIn("header-secret", repr(stored_profile))
        self.assertNotIn("header-secret", str(stored_profile.model_dump(mode="json")))
        loaded_credentials = self.repo.get_credentials(item.id)
        self.assertEqual(loaded_credentials.api_key, "api-secret")
        self.assertEqual(loaded_credentials.headers, {"X-Test": "header-secret"})
        self.assertNotIn("api-secret", repr(loaded_credentials))
        self.assertNotIn("header-secret", repr(loaded_credentials))
        self.assertNotIn("api_key", loaded_credentials.model_dump(mode="json"))
        self.assertNotIn("headers", loaded_credentials.model_dump(mode="json"))
        self.assertNotIn("api-secret", self.repo.profiles_file.read_text())
        self.assertNotIn("api-secret", self.repo.secrets_file.read_text())
        self.assertNotIn("header-secret", self.repo.secrets_file.read_text())

    def test_corrupt_secret_is_isolated_and_profile_can_be_deleted(self):
        first = profile("first")
        second = profile("second")
        self.repo.save_profile(first, credentials=ProviderCredentials(
            api_key="first-key", headers={"X-Test": "first-secret"}
        ))
        self.repo.save_profile(second, credentials=ProviderCredentials(
            api_key="second-key", headers={"X-Test": "second-secret"}
        ))
        secrets = json.loads(self.repo.secrets_file.read_text())
        secrets[first.id]["headers"] = "not-a-fernet-token"
        self.repo._write_json(self.repo.secrets_file, secrets)

        listed = self.repo.list_profiles()
        by_id = {item.id: item for item in listed}
        self.assertFalse(hasattr(by_id[first.id], "headers"))
        self.assertFalse(hasattr(by_id[second.id], "headers"))
        with self.assertRaises(ValueError):
            self.repo.get_credentials(first.id)
        self.assertEqual(self.repo.get_credentials(second.id).headers, {"X-Test": "second-secret"})
        self.repo.delete_profile(first.id)
        self.assertIsNone(self.repo.get_profile(first.id))
        self.assertIsNotNone(self.repo.get_profile(second.id))

    def test_transaction_journal_recovers_both_documents(self):
        self.repo._ensure_config_dir()
        expected = profile("recovered")
        metadata = [expected.model_dump(mode="json", exclude_none=True)]
        metadata[0].pop("headers", None)
        secrets = {expected.id: {"headers": self.repo.secure_store.encrypt_secret("{}")}}
        self.repo._write_json(
            self.repo.journal_file, {"profiles": metadata, "secrets": secrets}
        )
        self.assertEqual(self.repo.list_profiles()[0].id, expected.id)
        self.assertFalse(self.repo.journal_file.exists())
        self.assertEqual(json.loads(self.repo.secrets_file.read_text()), secrets)


    def test_transaction_recovery_retries_after_interrupted_document_replacement(self):
        self.repo._ensure_config_dir()
        expected = profile("interrupted-recovery")
        metadata = [expected.model_dump(mode="json", exclude_none=True)]
        secrets = {expected.id: {}}
        self.repo._write_json(
            self.repo.journal_file, {"profiles": metadata, "secrets": secrets}
        )

        original_write = self.repo._write_json
        calls = {"count": 0}

        def fail_second_document(path, data):
            calls["count"] += 1
            if calls["count"] == 2:
                raise OSError("simulated interruption")
            return original_write(path, data)

        self.repo._write_json = fail_second_document
        try:
            with self.assertRaisesRegex(OSError, "simulated interruption"):
                self.repo._recover_transaction()
        finally:
            self.repo._write_json = original_write

        self.assertTrue(self.repo.journal_file.exists())
        self.assertEqual(self.repo.list_profiles()[0].id, expected.id)
        self.assertFalse(self.repo.journal_file.exists())
        self.assertEqual(json.loads(self.repo.secrets_file.read_text()), secrets)

    def test_concurrent_profile_writes_preserve_all_profiles_and_credentials(self):
        count = 12

        def save_one(index):
            item = profile(f"concurrent-{index}")
            self.repo.save_profile(
                item,
                credentials=ProviderCredentials(api_key=f"key-{index}"),
            )
            return item.id

        with ThreadPoolExecutor(max_workers=6) as executor:
            profile_ids = list(executor.map(save_one, range(count)))

        listed = self.repo.list_profiles()
        self.assertEqual({item.id for item in listed}, set(profile_ids))
        for index, profile_id in enumerate(profile_ids):
            self.assertEqual(self.repo.get_api_key(profile_id), f"key-{index}")

    def test_get_profile_rejects_non_list_metadata(self):
        self.repo._ensure_config_dir()
        self.repo.profiles_file.write_text('{"id":"bad-root"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.repo.get_profile("bad-root")

    def test_invalid_base_url_and_duplicate_model_ids_rejected(self):
        with self.assertRaises(ValueError):
            ProviderProfile(name="bad", protocol=ProviderProtocol.OPENAI_CHAT, base_url="file:///tmp")
        with self.assertRaises(ValueError):
            ProviderProfile(
                name="duplicate",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url="https://example.test",
                models=[{"model_id": "same"}, {"model_id": "same"}],
            )
        valid_default = ProviderProfile(
            name="default-model",
            protocol=ProviderProtocol.OPENAI_CHAT,
            base_url="https://example.test",
            models=[ModelMeta(model_id="model-a")],
            default_model_id="model-a",
        )
        self.assertEqual(valid_default.default_model_id, "model-a")
        with self.assertRaises(ValueError):
            ProviderProfile(
                name="missing-default",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url="https://example.test",
                models=[ModelMeta(model_id="model-a")],
                default_model_id="missing-model",
            )

    def test_base_url_port_must_be_in_valid_range(self):
        for port in ("invalid", "0", "65536"):
            with self.subTest(port=port):
                with self.assertRaises(ValueError):
                    ProviderProfile(
                        name="invalid-port",
                        protocol=ProviderProtocol.OPENAI_CHAT,
                        base_url=f"https://example.test:{port}/v1",
                    )

        for port in ("1", "65535"):
            with self.subTest(port=port):
                item = ProviderProfile(
                    name="valid-port",
                    protocol=ProviderProtocol.OPENAI_CHAT,
                    base_url=f"https://example.test:{port}/v1",
                )
                self.assertEqual(item.base_url, f"https://example.test:{port}/v1")

    def test_encryption_key_is_private_and_corruption_is_reported(self):
        item = profile()
        self.repo.save_profile(item, credentials=ProviderCredentials(api_key="secret"))
        key = self.repo.secure_store.key_file
        self.assertTrue(key.exists())
        if sys.platform != "win32":
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
        key.write_text("invalid", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.repo.get_api_key(item.id)

    def test_missing_encryption_key_never_creates_replacement_or_overwrites_ciphertext(self):
        original = profile("original")
        self.repo.save_profile(
            original, credentials=ProviderCredentials(api_key="preserve-this-secret")
        )
        key_file = self.repo.secure_store.key_file
        key_file.unlink()
        original_ciphertext = self.repo.secrets_file.read_bytes()

        with self.assertRaisesRegex(ValueError, "本地密钥缺失"):
            self.repo.get_api_key(original.id)
        self.assertFalse(key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), original_ciphertext)

        with self.assertRaisesRegex(ValueError, "已有凭据密文"):
            self.repo.save_profile(
                profile("new-profile"),
                credentials=ProviderCredentials(api_key="new-secret"),
            )
        self.assertFalse(key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), original_ciphertext)
        self.assertIsNone(self.repo.get_profile("missing-profile"))

    def test_external_backend_partial_write_rolls_back_new_credentials(self):
        class FailingBackend:
            def __init__(self):
                self.values = {}
                self.fail_headers = True

            def get_secret(self, namespace, key):
                return self.values.get((namespace, key), "")

            def set_secret(self, namespace, key, value):
                if key == "headers" and self.fail_headers:
                    raise RuntimeError("simulated backend failure")
                self.values[(namespace, key)] = value

            def delete_secret(self, namespace, key):
                self.values.pop((namespace, key), None)

        backend = FailingBackend()
        root = Path(self.temp.name)
        repo = ConfigRepository(
            config_path=root / "rollback-config",
            cache_path=root / "rollback-cache",
            credential_backend=backend,
        )
        item = profile("rollback")
        with self.assertRaisesRegex(RuntimeError, "simulated backend failure"):
            repo.save_profile(item, credentials=ProviderCredentials(
                api_key="must-not-remain", headers={"X-Test": "header"}
            ))
        self.assertNotIn((item.id, "api_key"), backend.values)
        self.assertNotIn((item.id, "headers"), backend.values)
        self.assertIsNone(repo.get_profile(item.id))

    def test_external_backend_rollback_failure_is_reported(self):
        class FailingRollbackBackend:
            def __init__(self):
                self.values = {}
            def get_secret(self, namespace, key):
                return self.values.get((namespace, key), "")
            def set_secret(self, namespace, key, value):
                if key == "headers":
                    raise RuntimeError("simulated write failure")
                self.values[(namespace, key)] = value
            def delete_secret(self, namespace, key):
                if key == "api_key":
                    raise RuntimeError("simulated rollback failure")
                self.values.pop((namespace, key), None)

        backend = FailingRollbackBackend()
        root = Path(self.temp.name)
        repo = ConfigRepository(
            config_path=root / "rollback-failure-config",
            cache_path=root / "rollback-failure-cache",
            credential_backend=backend,
        )
        item = profile("rollback-failure")
        with self.assertRaisesRegex(RuntimeError, "回滚不完整"):
            repo.save_profile(item, credentials=ProviderCredentials(
                api_key="possibly-orphaned", headers={"X-Test": "header"}
            ))
        self.assertIn((item.id, "api_key"), backend.values)

    def test_injected_credential_backend_supports_write_and_delete(self):
        class MemoryBackend:
            def __init__(self):
                self.values = {}

            def get_secret(self, namespace, key):
                return self.values.get((namespace, key), "")

            def set_secret(self, namespace, key, value):
                if value:
                    self.values[(namespace, key)] = value
                else:
                    self.values.pop((namespace, key), None)

            def delete_secret(self, namespace, key):
                self.values.pop((namespace, key), None)

        backend = MemoryBackend()
        root = Path(self.temp.name)
        repo = ConfigRepository(
            config_path=root / "external-config",
            cache_path=root / "external-cache",
            credential_backend=backend,
        )
        item = profile("external")
        repo.save_profile(item, credentials=ProviderCredentials(
            api_key="external-key", headers={"X-External": "header"}
        ))
        self.assertEqual(repo.get_credentials(item.id).api_key, "external-key")
        self.assertEqual(repo.get_credentials(item.id).headers, {"X-External": "header"})
        self.assertFalse(hasattr(repo.get_profile(item.id), "headers"))
        repo.delete_profile(item.id)
        self.assertEqual(repo.get_api_key(item.id), "")
        self.assertIsNone(repo.get_profile(item.id))


if __name__ == "__main__":
    unittest.main()
