import multiprocessing
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.storage.credential_backend import EncryptedFileCredentialBackend
from bot.storage.secure_store import SecureStore


def _write_secret_in_process(args):
    data_path, key_path, index = args
    backend = EncryptedFileCredentialBackend(
        Path(data_path), SecureStore(Path(key_path))
    )
    backend.set_secret("process-namespace", f"key-{index}", f"secret-{index}")
    return index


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

    def test_multiple_processes_do_not_lose_concurrent_updates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data_file = root / "secrets.json"
            key_file = root / "fernet.key"
            jobs = [(str(data_file), str(key_file), index) for index in range(8)]
            context = multiprocessing.get_context("spawn")

            with ProcessPoolExecutor(max_workers=4, mp_context=context) as executor:
                completed = list(executor.map(_write_secret_in_process, jobs))

            self.assertEqual(set(completed), set(range(8)))
            reader = EncryptedFileCredentialBackend(data_file, SecureStore(key_file))
            for index in range(8):
                self.assertEqual(
                    reader.get_secret("process-namespace", f"key-{index}"),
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
