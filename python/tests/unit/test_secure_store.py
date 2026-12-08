import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.storage.secure_store import SecureStore


class SecureStoreConcurrencyTests(unittest.TestCase):
    def test_concurrent_key_creation_publishes_one_complete_key(self):
        with tempfile.TemporaryDirectory() as temp:
            key_file = Path(temp) / "config" / "fernet.key"
            stores = [SecureStore(key_file) for _ in range(12)]

            with ThreadPoolExecutor(max_workers=12) as executor:
                keys = list(executor.map(lambda store: store.load_or_create_key(), stores))

            self.assertEqual(len(set(keys)), 1)
            self.assertEqual(key_file.read_bytes(), keys[0])
            for index, store in enumerate(stores):
                plaintext = f"secret-{index}"
                token = store.encrypt_secret(plaintext)
                self.assertEqual(store.decrypt_secret(token), plaintext)

            self.assertEqual(list(key_file.parent.glob("fernet.key.*.tmp")), [])
            if sys.platform != "win32":
                self.assertEqual(key_file.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
