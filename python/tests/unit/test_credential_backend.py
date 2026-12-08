import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.storage.credential_backend import EncryptedFileCredentialBackend
from bot.storage.secure_store import SecureStore


class EncryptedFileCredentialBackendConcurrencyTests(unittest.TestCase):
    def test_independent_instances_do_not_lose_concurrent_updates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data_file = root / "secrets.json"
            key_file = root / "fernet.key"
            backends = [
                EncryptedFileCredentialBackend(data_file, SecureStore(key_file))
                for _ in range(2)
            ]
            count = 24

            def write_one(index):
                backend = backends[index % len(backends)]
                backend.set_secret("shared-namespace", f"key-{index}", f"secret-{index}")

            with ThreadPoolExecutor(max_workers=12) as executor:
                list(executor.map(write_one, range(count)))

            reader = backends[0]
            for index in range(count):
                self.assertEqual(
                    reader.get_secret("shared-namespace", f"key-{index}"),
                    f"secret-{index}",
                )

    def test_delete_is_serialized_and_preserves_other_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "secrets.json"
            key = root / "fernet.key"
            first = EncryptedFileCredentialBackend(path, SecureStore(key))
            second = EncryptedFileCredentialBackend(path, SecureStore(key))
            first.set_secret("ns", "keep", "keep-secret")
            first.set_secret("ns", "remove", "remove-secret")

            second.delete_secret("ns", "remove")

            self.assertEqual(first.get_secret("ns", "keep"), "keep-secret")
            self.assertEqual(first.get_secret("ns", "remove"), "")


if __name__ == "__main__":
    unittest.main()
