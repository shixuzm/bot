import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import tempfile
import unittest
from pathlib import Path
from cryptography.fernet import Fernet
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.storage.config_repo import ConfigRepository
from bot.storage.credential_backend import EncryptedFileCredentialBackend
from bot.storage.secure_store import SecureStore
from bot.domain.models import ModelMeta, ProviderProfile, ProviderProtocol
from providers.credentials import ProviderCredentials
from providers.routing import ModelRoute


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

    def test_credentials_snapshot_returns_atomic_profile_version(self):
        item = profile("versioned-credentials")
        self.repo.save_profile(
            item,
            credentials=ProviderCredentials(api_key="versioned-secret"),
        )

        first_credentials, first_version = self.repo.get_credentials_snapshot(item.id)
        self.assertEqual(first_credentials.api_key, "versioned-secret")
        self.assertEqual(first_version, item.updated_at.isoformat())

        item.base_url = "https://changed-provider.example/v1"
        self.repo.save_profile(
            item,
            credentials=ProviderCredentials(api_key="rotated-versioned-secret"),
        )
        second_credentials, second_version = self.repo.get_credentials_snapshot(item.id)

        self.assertEqual(second_credentials.api_key, "rotated-versioned-secret")
        self.assertEqual(second_version, item.updated_at.isoformat())
        self.assertNotEqual(first_version, second_version)

    def test_route_round_trip_is_secret_free_and_profile_delete_cascades(self):
        item = profile("route-owner")
        self.repo.save_profile(
            item,
            credentials=ProviderCredentials(
                api_key="route-owner-secret",
                headers={"X-Route": "private-route-header"},
            ),
        )
        route = ModelRoute(profile_id=item.id, model_id=None)
        stored = self.repo.save_route(route)

        loaded = self.repo.get_route(stored.id)
        self.assertEqual(loaded.id, stored.id)
        self.assertEqual(loaded.profile_id, item.id)
        self.assertEqual(loaded.created_at, stored.created_at)
        self.assertEqual(loaded.updated_at, stored.updated_at)
        self.assertEqual(self.repo.list_routes(), [stored])
        route_text = self.repo.routes_file.read_text(encoding="utf-8")
        self.assertNotIn("route-owner-secret", route_text)
        self.assertNotIn("private-route-header", route_text)
        self.assertNotIn("api_key", repr(loaded))

        self.repo.delete_profile(item.id)
        self.assertIsNone(self.repo.get_profile(item.id))
        self.assertIsNone(self.repo.get_route(stored.id))
        self.assertEqual(self.repo.list_routes(), [])

    def test_save_route_rejects_missing_profile_and_delete_is_idempotent(self):
        with self.assertRaisesRegex(ValueError, "Provider Profile 不存在"):
            self.repo.save_route(ModelRoute(profile_id="missing-profile"))
        self.assertEqual(self.repo.list_routes(), [])
        self.assertFalse(self.repo.delete_route("missing-route"))

    def test_legacy_config_without_routes_file_reads_as_empty(self):
        item = profile("legacy-no-routes")
        self.repo._ensure_config_dir()
        self.repo._write_json(
            self.repo.profiles_file,
            [item.model_dump(mode="json", exclude_none=True)],
        )
        self.repo._write_json(self.repo.secrets_file, {})
        self.assertFalse(self.repo.routes_file.exists())
        self.assertEqual(self.repo.list_routes(), [])
        self.assertFalse(self.repo.routes_file.exists())

    def test_route_transaction_recovers_after_interrupted_routes_document_write(self):
        item = profile("route-transaction")
        self.repo.save_profile(item)
        route = ModelRoute(profile_id=item.id)
        original_write = self.repo._write_json
        calls = {"count": 0}

        def fail_route_document_once(path, data):
            calls["count"] += 1
            if path == self.repo.routes_file and not calls["failed"]:
                calls["failed"] = True
                raise OSError("simulated routes document interruption")
            return original_write(path, data)

        calls["failed"] = False
        self.repo._write_json = fail_route_document_once
        try:
            with self.assertRaisesRegex(OSError, "routes document interruption"):
                self.repo.save_route(route)
        finally:
            self.repo._write_json = original_write

        self.assertTrue(self.repo.journal_file.exists())
        self.assertEqual(self.repo.routes_file.read_text(encoding="utf-8"), "[]")
        recovered = self.repo.get_route(route.id)
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered.profile_id, item.id)
        self.assertFalse(self.repo.journal_file.exists())

    def test_old_transaction_journal_preserves_existing_routes(self):
        item = profile("legacy-journal-route")
        self.repo.save_profile(item)
        route = self.repo.save_route(ModelRoute(profile_id=item.id))
        expected_routes = self.repo.routes_file.read_bytes()

        metadata = [item.model_dump(mode="json", exclude_none=True)]
        secrets = {item.id: {}}
        self.repo._write_json(
            self.repo.journal_file,
            {"profiles": metadata, "secrets": secrets},
        )

        self.assertEqual(self.repo.get_route(route.id), route)
        self.assertEqual(self.repo.routes_file.read_bytes(), expected_routes)
        self.assertFalse(self.repo.journal_file.exists())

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

    def test_private_provider_network_requires_explicit_opt_in(self):
        with self.assertRaisesRegex(ValueError, "allow_private_network"):
            ProviderProfile(
                name="implicit-local-http",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url="http://127.0.0.1:8000/v1",
            )

        local_http = ProviderProfile(
            name="explicit-local-http",
            protocol=ProviderProtocol.OPENAI_CHAT,
            base_url="http://127.0.0.1:8000/v1",
            allow_private_network=True,
        )
        self.assertTrue(local_http.allow_private_network)

        private_https = ProviderProfile(
            name="explicit-private-https",
            protocol=ProviderProtocol.OPENAI_CHAT,
            base_url="https://192.168.10.20/v1",
            allow_private_network=True,
        )
        self.assertTrue(private_https.allow_private_network)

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

    def test_encrypted_key_backup_restores_existing_credentials_safely(self):
        item = profile("backup-restore")
        credentials = ProviderCredentials(
            api_key="backup-api-secret",
            headers={"X-Backup": "backup-header-secret"},
        )
        self.repo.save_profile(item, credentials=credentials)
        key_file = self.repo.secure_store.key_file
        original_key = key_file.read_bytes()
        original_ciphertext = self.repo.secrets_file.read_bytes()
        backup = Path(self.temp.name) / "fernet-key.backup.json"
        passphrase = "correct horse battery staple"

        self.repo.backup_encryption_key(backup, passphrase)
        backup_bytes = backup.read_bytes()
        self.assertNotIn(original_key, backup_bytes)
        self.assertNotIn(passphrase.encode("utf-8"), backup_bytes)
        self.assertNotIn(b"backup-api-secret", backup_bytes)
        self.assertNotIn(b"backup-header-secret", backup_bytes)
        if sys.platform != "win32":
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            self.repo.backup_encryption_key(backup, passphrase)

        key_file.unlink()
        with self.assertRaisesRegex(ValueError, "口令错误或备份文件损坏"):
            self.repo.restore_encryption_key_backup(
                backup, "incorrect horse battery staple"
            )
        self.assertFalse(key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), original_ciphertext)

        unsupported = json.loads(backup_bytes)
        unsupported["version"] = 999
        backup.write_text(json.dumps(unsupported), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "口令错误或备份文件损坏"):
            self.repo.restore_encryption_key_backup(backup, passphrase)
        self.assertFalse(key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), original_ciphertext)

        tampered = json.loads(backup_bytes)
        original_token = tampered["token"]
        tampered["token"] = ("A" if original_token[0] != "A" else "B") + original_token[1:]
        backup.write_text(json.dumps(tampered), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "口令错误或备份文件损坏"):
            self.repo.restore_encryption_key_backup(backup, passphrase)
        self.assertFalse(key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), original_ciphertext)
        backup.write_bytes(backup_bytes)

        self.repo.restore_encryption_key_backup(backup, passphrase)
        self.assertEqual(key_file.read_bytes(), original_key)
        restored = self.repo.get_credentials(item.id)
        self.assertEqual(restored.api_key, credentials.api_key)
        self.assertEqual(restored.headers, credentials.headers)
        with self.assertRaises(FileExistsError):
            self.repo.restore_encryption_key_backup(backup, passphrase)

    def test_backup_from_another_profile_store_cannot_be_restored(self):
        first = profile("backup-target")
        self.repo.save_profile(first, credentials=ProviderCredentials(api_key="target-secret"))
        original_ciphertext = self.repo.secrets_file.read_bytes()
        self.repo.secure_store.key_file.unlink()

        other_root = Path(self.temp.name) / "other"
        other = ConfigRepository(
            config_path=other_root / "config",
            cache_path=other_root / "cache",
        )
        other_profile = profile("backup-source")
        other.save_profile(
            other_profile, credentials=ProviderCredentials(api_key="different-secret")
        )
        backup = other_root / "fernet-key.backup.json"
        other.backup_encryption_key(backup, "correct horse battery staple")

        with self.assertRaisesRegex(ValueError, "候选密钥无法解开"):
            self.repo.restore_encryption_key_backup(
                backup, "correct horse battery staple"
            )
        self.assertFalse(self.repo.secure_store.key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), original_ciphertext)

    def test_key_rotation_reencrypts_credentials_and_rejects_stale_backup(self):
        item = profile("rotation")
        credentials = ProviderCredentials(
            api_key="rotation-api-secret",
            headers={"X-Rotation": "rotation-header-secret"},
        )
        self.repo.save_profile(item, credentials=credentials)
        old_key = self.repo.secure_store.key_file.read_bytes()
        old_backup = Path(self.temp.name) / "old-key.backup.json"
        new_backup = Path(self.temp.name) / "new-key.backup.json"
        passphrase = "correct horse battery staple"
        self.repo.backup_encryption_key(old_backup, passphrase)

        new_key_id = self.repo.rotate_encryption_key()
        new_key = self.repo.secure_store.key_file.read_bytes()
        self.assertNotEqual(new_key, old_key)
        self.assertEqual(hashlib.sha256(new_key).hexdigest(), new_key_id)
        self.assertEqual(self.repo.get_credentials(item.id).api_key, credentials.api_key)
        self.assertEqual(self.repo.get_credentials(item.id).headers, credentials.headers)
        self.assertFalse(self.repo.journal_file.exists())
        self.repo.backup_encryption_key(new_backup, passphrase)

        ciphertext_after_rotation = self.repo.secrets_file.read_bytes()
        self.repo.secure_store.key_file.unlink()
        with self.assertRaisesRegex(ValueError, "候选密钥无法解开"):
            self.repo.restore_encryption_key_backup(old_backup, passphrase)
        self.assertFalse(self.repo.secure_store.key_file.exists())
        self.assertEqual(self.repo.secrets_file.read_bytes(), ciphertext_after_rotation)

        self.repo.restore_encryption_key_backup(new_backup, passphrase)
        self.assertEqual(self.repo.get_credentials(item.id).api_key, credentials.api_key)
        self.assertEqual(self.repo.get_credentials(item.id).headers, credentials.headers)

    def test_key_rotation_recovers_after_journal_or_profile_only_writes(self):
        for failing_path_name in ("profiles", "secrets"):
            with self.subTest(failing_path=failing_path_name):
                root = Path(self.temp.name) / failing_path_name
                repo = ConfigRepository(
                    config_path=root / "config",
                    cache_path=root / "cache",
                )
                item = profile(f"rotation-{failing_path_name}-partial")
                credentials = ProviderCredentials(api_key=f"recover-{failing_path_name}")
                repo.save_profile(item, credentials=credentials)
                old_key = repo.secure_store.key_file.read_bytes()
                target = (
                    repo.profiles_file
                    if failing_path_name == "profiles"
                    else repo.secrets_file
                )
                original_write = repo._write_json
                failed = {"value": False}

                def fail_target_once(path, data):
                    if path == target and not failed["value"]:
                        failed["value"] = True
                        raise OSError(f"simulated crash before {failing_path_name} write")
                    return original_write(path, data)

                repo._write_json = fail_target_once
                try:
                    with self.assertRaisesRegex(OSError, "simulated crash"):
                        repo.rotate_encryption_key()
                finally:
                    repo._write_json = original_write

                self.assertTrue(repo.journal_file.exists())
                self.assertEqual(repo.secure_store.key_file.read_bytes(), old_key)
                journal_bytes = repo.journal_file.read_bytes()
                rotation = json.loads(journal_bytes)["key_rotation"]
                wrapped_new_key = Fernet(old_key).decrypt(
                    rotation["new_key_wrapped_by_old"].encode("ascii")
                )
                self.assertNotIn(old_key, journal_bytes)
                self.assertNotIn(wrapped_new_key, journal_bytes)
                self.assertNotIn(credentials.api_key.encode("utf-8"), journal_bytes)

                self.assertEqual(repo.get_credentials(item.id).api_key, credentials.api_key)
                self.assertNotEqual(repo.secure_store.key_file.read_bytes(), old_key)
                self.assertFalse(repo.journal_file.exists())

    def test_key_rotation_recovers_if_interrupted_before_key_replacement(self):
        item = profile("rotation-before-key")
        credentials = ProviderCredentials(api_key="recover-before-key")
        self.repo.save_profile(item, credentials=credentials)
        old_key = self.repo.secure_store.key_file.read_bytes()
        original_replace = self.repo.secure_store.replace_key_atomically

        def fail_replace(*args, **kwargs):
            raise OSError("simulated crash before key replacement")

        self.repo.secure_store.replace_key_atomically = fail_replace
        try:
            with self.assertRaisesRegex(OSError, "simulated crash"):
                self.repo.rotate_encryption_key()
        finally:
            self.repo.secure_store.replace_key_atomically = original_replace

        self.assertEqual(self.repo.secure_store.key_file.read_bytes(), old_key)
        self.assertTrue(self.repo.journal_file.exists())
        self.assertEqual(self.repo.get_credentials(item.id).api_key, credentials.api_key)
        self.assertNotEqual(self.repo.secure_store.key_file.read_bytes(), old_key)
        self.assertFalse(self.repo.journal_file.exists())

    def test_key_rotation_recovers_if_interrupted_after_key_replacement(self):
        item = profile("rotation-after-key")
        credentials = ProviderCredentials(api_key="recover-after-key")
        self.repo.save_profile(item, credentials=credentials)
        old_key = self.repo.secure_store.key_file.read_bytes()
        original_unlink = Path.unlink
        failed = {"value": False}

        def fail_journal_cleanup(path, *args, **kwargs):
            if path == self.repo.journal_file and not failed["value"]:
                failed["value"] = True
                raise OSError("simulated crash before journal cleanup")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", new=fail_journal_cleanup):
            with self.assertRaisesRegex(OSError, "simulated crash"):
                self.repo.rotate_encryption_key()

        self.assertNotEqual(self.repo.secure_store.key_file.read_bytes(), old_key)
        self.assertTrue(self.repo.journal_file.exists())
        self.assertEqual(self.repo.get_credentials(item.id).api_key, credentials.api_key)
        self.assertFalse(self.repo.journal_file.exists())

    def test_key_rotation_fails_closed_if_current_key_matches_neither_transaction_key(self):
        item = profile("rotation-unknown-key")
        self.repo.save_profile(item, credentials=ProviderCredentials(api_key="unknown-key-secret"))
        original_replace = self.repo.secure_store.replace_key_atomically

        def fail_replace(*args, **kwargs):
            raise OSError("simulated interruption")

        self.repo.secure_store.replace_key_atomically = fail_replace
        try:
            with self.assertRaisesRegex(OSError, "simulated interruption"):
                self.repo.rotate_encryption_key()
        finally:
            self.repo.secure_store.replace_key_atomically = original_replace

        journal_before = self.repo.journal_file.read_bytes()
        profiles_before = self.repo.profiles_file.read_bytes()
        secrets_before = self.repo.secrets_file.read_bytes()
        unknown_key = Fernet.generate_key()
        self.repo.secure_store.key_file.write_bytes(unknown_key)

        with self.assertRaisesRegex(ValueError, "密钥轮换事务无法验证"):
            self.repo.get_credentials(item.id)

        self.assertEqual(self.repo.secure_store.key_file.read_bytes(), unknown_key)
        self.assertEqual(self.repo.journal_file.read_bytes(), journal_before)
        self.assertEqual(self.repo.profiles_file.read_bytes(), profiles_before)
        self.assertEqual(self.repo.secrets_file.read_bytes(), secrets_before)

    def test_key_rotation_rejects_corrupt_ciphertext_without_changing_key(self):
        item = profile("rotation-corrupt")
        self.repo.save_profile(item, credentials=ProviderCredentials(api_key="original-secret"))
        old_key = self.repo.secure_store.key_file.read_bytes()
        secrets = json.loads(self.repo.secrets_file.read_text(encoding="utf-8"))
        secrets[item.id]["api_key"] = "not-a-valid-fernet-token"
        self.repo._write_json(self.repo.secrets_file, secrets)
        corrupted = self.repo.secrets_file.read_bytes()

        with self.assertRaises(ValueError):
            self.repo.rotate_encryption_key()

        self.assertEqual(self.repo.secure_store.key_file.read_bytes(), old_key)
        self.assertEqual(self.repo.secrets_file.read_bytes(), corrupted)
        self.assertFalse(self.repo.journal_file.exists())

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

    def test_repository_lock_scope_also_blocks_direct_default_backend_writes(self):
        started = Event()

        def write_directly():
            started.set()
            self.repo.credential_backend.set_secret("direct", "api_key", "direct-secret")

        with ThreadPoolExecutor(max_workers=1) as executor:
            with self.repo._locked():
                future = executor.submit(write_directly)
                self.assertTrue(started.wait(timeout=5))
                self.assertFalse(future.done())
            future.result(timeout=5)

        self.assertEqual(
            self.repo.credential_backend.get_secret("direct", "api_key"),
            "direct-secret",
        )

    def test_shared_secrets_path_rejects_a_different_encryption_key(self):
        root = Path(self.temp.name)
        config_root = root / "shared-config"
        backend = EncryptedFileCredentialBackend(
            config_root / "secrets.json",
            SecureStore(config_root / "different-fernet.key"),
        )
        with self.assertRaisesRegex(ValueError, "必须使用同一加密密钥文件"):
            ConfigRepository(
                config_path=config_root,
                cache_path=root / "shared-cache",
                credential_backend=backend,
            )

    def test_injected_file_backend_with_separate_path_remains_external(self):
        root = Path(self.temp.name)
        external_root = root / "external-backend"
        external_root.mkdir()
        backend = EncryptedFileCredentialBackend(
            external_root / "secrets.json",
            SecureStore(external_root / "fernet.key"),
        )
        repo = ConfigRepository(
            config_path=root / "separate-config",
            cache_path=root / "separate-cache",
            credential_backend=backend,
        )
        self.assertFalse(repo._uses_file_backend())

        item = profile("separate-file-backend")
        repo.save_profile(
            item,
            credentials=ProviderCredentials(
                api_key="external-file-key",
                headers={"X-External-File": "external-file-header"},
            ),
        )

        self.assertEqual(repo.get_credentials(item.id).api_key, "external-file-key")
        self.assertEqual(
            repo.get_credentials(item.id).headers,
            {"X-External-File": "external-file-header"},
        )
        self.assertTrue(backend.path.exists())
        self.assertFalse(repo.secure_store.key_file.exists())

    def test_external_backend_delete_profile_cascades_persisted_routes(self):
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
            config_path=root / "external-route-config",
            cache_path=root / "external-route-cache",
            credential_backend=backend,
        )
        item = profile("external-route-owner")
        repo.save_profile(
            item,
            credentials=ProviderCredentials(api_key="external-route-secret"),
        )
        route = repo.save_route(ModelRoute(profile_id=item.id))

        self.assertIsNotNone(repo.get_route(route.id))
        repo.delete_profile(item.id)

        self.assertIsNone(repo.get_route(route.id))
        self.assertEqual(repo.list_routes(), [])
        self.assertEqual(repo.get_credentials(item.id).api_key, "")
        self.assertNotIn((item.id, "api_key"), backend.values)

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
