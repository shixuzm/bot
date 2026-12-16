import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pydantic_ai import Conversation
from pydantic_ai.messages import ModelRequest

from bot.storage.sqlite_conversation_store import SQLiteConversationStore
from pydantic_ai.conversation_store import ConversationConflict


class SQLiteConversationStoreTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "conversations.sqlite3"
        self.store = SQLiteConversationStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    async def test_round_trip_survives_store_reopen_and_preserves_usage(self):
        conversation = Conversation(
            conversation_id="conversation-round-trip",
            messages=[ModelRequest.user_text_prompt("remember the first turn")],
        )
        conversation.usage.requests = 3
        await self.store.save(conversation, scope="local-user")

        reopened = SQLiteConversationStore(self.path)
        loaded = await reopened.load(conversation.conversation_id, scope="local-user")

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.messages, conversation.messages)
        self.assertEqual(loaded.usage.requests, 3)
        self.assertEqual(loaded.revision, conversation.revision)

    async def test_scope_is_enforced_by_load_and_list(self):
        conversation = Conversation(
            conversation_id="conversation-scoped",
            messages=[ModelRequest.user_text_prompt("private to alice")],
        )
        await self.store.save(conversation, scope="alice")

        self.assertIsNone(await self.store.load("conversation-scoped", scope="bob"))
        self.assertEqual(
            [record.conversation_id for record in await self.store.list_conversations(scope="alice")],
            ["conversation-scoped"],
        )
        self.assertEqual(
            await self.store.list_conversations(scope="bob"),
            [],
        )

    async def test_stale_writer_is_rejected_without_overwriting_history(self):
        conversation = Conversation(
            conversation_id="conversation-conflict",
            messages=[ModelRequest.user_text_prompt("initial")],
        )
        await self.store.save(conversation, scope="user")

        writer_a = await self.store.load("conversation-conflict", scope="user")
        writer_b = await self.store.load("conversation-conflict", scope="user")
        writer_a.messages.append(ModelRequest.user_text_prompt("writer a"))
        writer_b.messages.append(ModelRequest.user_text_prompt("writer b"))

        await self.store.save(writer_a, scope="user")
        with self.assertRaises(ConversationConflict):
            await self.store.save(writer_b, scope="user")

        latest = await self.store.load("conversation-conflict", scope="user")
        self.assertEqual(
            [message.parts[0].content for message in latest.messages],
            ["initial", "writer a"],
        )

    async def test_fork_shares_history_and_delete_garbage_collects_only_unreachable_entries(self):
        original = Conversation(
            conversation_id="conversation-original",
            messages=[
                ModelRequest.user_text_prompt("shared first turn"),
                ModelRequest.user_text_prompt("shared second turn"),
            ],
        )
        await self.store.save(original, scope="user")

        forked = await self.store.fork(
            "conversation-original",
            new_conversation_id="conversation-fork",
            scope="user",
        )
        await self.store.delete("conversation-original", scope="user")

        loaded_fork = await self.store.load("conversation-fork", scope="user")
        self.assertEqual(loaded_fork.messages, forked.messages)
        with sqlite3.connect(self.path) as connection:
            entry_count = connection.execute(
                "SELECT COUNT(*) FROM bot_conversation_entries"
            ).fetchone()[0]
        self.assertEqual(entry_count, 2)

        await self.store.delete("conversation-fork", scope="user")
        with sqlite3.connect(self.path) as connection:
            entry_count_after_delete = connection.execute(
                "SELECT COUNT(*) FROM bot_conversation_entries"
            ).fetchone()[0]
        self.assertEqual(entry_count_after_delete, 0)

    async def test_metadata_update_does_not_change_revision_or_lose_on_next_save(self):
        conversation = Conversation(
            conversation_id="conversation-metadata",
            messages=[ModelRequest.user_text_prompt("hello")],
        )
        await self.store.save(conversation, scope="user")
        revision = conversation.revision

        updated = await self.store.update(
            "conversation-metadata",
            title="Conversation title",
            metadata={"model": "mock-model"},
            scope="user",
        )
        self.assertEqual(updated.revision, revision)

        conversation.messages.append(ModelRequest.user_text_prompt("second turn"))
        await self.store.save(conversation, scope="user")
        loaded = await self.store.load("conversation-metadata", scope="user")
        record = await self.store.read_record("conversation-metadata")
        self.assertEqual(len(loaded.messages), 2)
        self.assertEqual(record.title, "Conversation title")
        self.assertEqual(record.metadata, {"model": "mock-model"})


if __name__ == "__main__":
    unittest.main()
