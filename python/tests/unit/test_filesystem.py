import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.storage._filesystem import ensure_directory


class DurableDirectoryTests(unittest.TestCase):
    def test_nested_directory_creation_syncs_each_parent_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "config" / "nested"

            with patch("bot.storage._filesystem.fsync_directory") as sync_directory:
                result = ensure_directory(target, 0o700)

            self.assertEqual(result, target)
            self.assertTrue(target.is_dir())
            self.assertGreaterEqual(sync_directory.call_count, 2)
            self.assertEqual(sync_directory.call_args_list[:2], [
                call(root),
                call(root / "config"),
            ])

    def test_existing_directory_is_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "existing"
            target.mkdir()
            result = ensure_directory(target, 0o700)
            self.assertEqual(result, target)
            self.assertTrue(target.is_dir())


if __name__ == "__main__":
    unittest.main()
