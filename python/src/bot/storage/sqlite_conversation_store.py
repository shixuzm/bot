"""SQLite backend for PydanticAI's append-only ConversationStore."""

from __future__ import annotations

import asyncio
import dataclasses
import os
import sqlite3
from pathlib import Path
from typing import Sequence

from pydantic import TypeAdapter
from pydantic_ai.conversation_store import (
    ConversationConflict,
    ConversationDetails,
    ConversationEntry,
    ConversationRecord,
    ConversationStore,
)

_RECORD_ADAPTER = TypeAdapter(ConversationRecord)
_ENTRY_ADAPTER = TypeAdapter(ConversationEntry)

SCHEMA_VERSION = 1
DATABASE_FILE_MODE = 0o600
DATABASE_DIR_MODE = 0o700


class SQLiteConversationStore(ConversationStore):
    """Durable local conversation history backed by SQLite.

    Messages are stored once in a parent-linked log. Records point at their
    current head and preserved branch tips, so forks can share history without
    copying message content.
    """

    def __init__(self, path: str | Path, *, timeout: float = 10.0) -> None:
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("SQLite ConversationStore timeout must be a positive number")

        self.path = Path(path).expanduser()
        self.timeout = float(timeout)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=DATABASE_DIR_MODE)

        if os.name == "posix":
            os.chmod(self.path.parent, DATABASE_DIR_MODE)
            if not self.path.exists():
                descriptor = os.open(
                    self.path,
                    os.O_CREAT | os.O_RDWR,
                    DATABASE_FILE_MODE,
                )
                os.close(descriptor)
            os.chmod(self.path, DATABASE_FILE_MODE)

        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path,
            timeout=self.timeout,
            isolation_level=None,
        )
        connection.execute(f"PRAGMA busy_timeout = {int(self.timeout * 1000)}")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Conversation database schema {version} is newer than supported "
                    f"schema {SCHEMA_VERSION}"
                )

            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS bot_conversation_records (
                        conversation_id TEXT PRIMARY KEY,
                        scope TEXT,
                        updated_at TEXT NOT NULL,
                        head_id TEXT,
                        revision TEXT NOT NULL,
                        payload BLOB NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                    idx_bot_conversation_records_scope_updated
                    ON bot_conversation_records(scope, updated_at DESC)
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                    idx_bot_conversation_records_updated
                    ON bot_conversation_records(updated_at DESC)
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS bot_conversation_entries (
                        id TEXT PRIMARY KEY,
                        parent_id TEXT,
                        payload BLOB NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                    idx_bot_conversation_entries_parent
                    ON bot_conversation_entries(parent_id)
                    """
                )
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        finally:
            connection.close()

    async def read_record(self, conversation_id: str) -> ConversationRecord | None:
        return await asyncio.to_thread(self._read_record_sync, conversation_id)

    def _read_record_sync(self, conversation_id: str) -> ConversationRecord | None:
        connection = self._connect()
        try:
            row = connection.execute(
                """
                SELECT payload
                FROM bot_conversation_records
                WHERE conversation_id = ?
                """,
                (conversation_id,),
            ).fetchone()
            return None if row is None else _RECORD_ADAPTER.validate_json(row[0])
        finally:
            connection.close()

    async def read_records(
        self,
        *,
        scope: str | None = None,
        limit: int | None = None,
    ) -> Sequence[ConversationRecord]:
        if limit is not None and limit < 0:
            raise ValueError("Conversation list limit must not be negative")
        return await asyncio.to_thread(self._read_records_sync, scope, limit)

    def _read_records_sync(
        self,
        scope: str | None,
        limit: int | None,
    ) -> Sequence[ConversationRecord]:
        connection = self._connect()
        try:
            query = "SELECT payload FROM bot_conversation_records"
            parameters: list[object] = []
            if scope is not None:
                query += " WHERE scope = ?"
                parameters.append(scope)
            query += " ORDER BY updated_at DESC, conversation_id ASC"
            if limit is not None:
                query += " LIMIT ?"
                parameters.append(limit)
            rows = connection.execute(query, parameters).fetchall()
            return [_RECORD_ADAPTER.validate_json(row[0]) for row in rows]
        finally:
            connection.close()

    async def write_record(
        self,
        record: ConversationRecord,
        *,
        new_entries: Sequence[ConversationEntry] = (),
        expected_revision: str | None,
    ) -> None:
        await asyncio.to_thread(
            self._write_record_sync,
            record,
            tuple(new_entries),
            expected_revision,
        )

    def _write_record_sync(
        self,
        record: ConversationRecord,
        new_entries: tuple[ConversationEntry, ...],
        expected_revision: str | None,
    ) -> None:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                stored_row = connection.execute(
                    """
                    SELECT payload
                    FROM bot_conversation_records
                    WHERE conversation_id = ?
                    """,
                    (record.conversation_id,),
                ).fetchone()
                stored_record = (
                    None
                    if stored_row is None
                    else _RECORD_ADAPTER.validate_json(stored_row[0])
                )
                actual_revision = (
                    stored_record.revision if stored_record is not None else None
                )
                if actual_revision != expected_revision:
                    raise ConversationConflict(record.conversation_id)
                if stored_record is not None and stored_record.scope != record.scope:
                    raise ConversationConflict(record.conversation_id)

                available_ids = {
                    row[0]
                    for row in connection.execute(
                        "SELECT id FROM bot_conversation_entries"
                    ).fetchall()
                }

                for entry in new_entries:
                    if entry.id in available_ids:
                        raise ConversationConflict(record.conversation_id)
                    if entry.parent_id is not None and entry.parent_id not in available_ids:
                        raise ConversationConflict(record.conversation_id)

                    connection.execute(
                        """
                        INSERT INTO bot_conversation_entries(id, parent_id, payload)
                        VALUES (?, ?, ?)
                        """,
                        (
                            entry.id,
                            entry.parent_id,
                            _ENTRY_ADAPTER.dump_json(entry),
                        ),
                    )
                    available_ids.add(entry.id)

                if record.head_id is not None and record.head_id not in available_ids:
                    raise ConversationConflict(record.conversation_id)
                if any(branch_id not in available_ids for branch_id in record.branches):
                    raise ConversationConflict(record.conversation_id)

                # A concurrent title/metadata update must not be undone by save.
                stored_for_write = record
                if stored_record is not None:
                    stored_for_write = dataclasses.replace(
                        record,
                        title=stored_record.title,
                        metadata=stored_record.metadata,
                    )

                connection.execute(
                    """
                    INSERT INTO bot_conversation_records(
                        conversation_id, scope, updated_at, head_id, revision, payload
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(conversation_id) DO UPDATE SET
                        scope = excluded.scope,
                        updated_at = excluded.updated_at,
                        head_id = excluded.head_id,
                        revision = excluded.revision,
                        payload = excluded.payload
                    """,
                    (
                        stored_for_write.conversation_id,
                        stored_for_write.scope,
                        stored_for_write.updated_at.isoformat(),
                        stored_for_write.head_id,
                        stored_for_write.revision,
                        _RECORD_ADAPTER.dump_json(stored_for_write),
                    ),
                )
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        finally:
            connection.close()

    async def write_details(
        self,
        conversation_id: str,
        details: ConversationDetails,
        *,
        expected_revision: str,
        expected: ConversationDetails | None = None,
    ) -> ConversationRecord:
        return await asyncio.to_thread(
            self._write_details_sync,
            conversation_id,
            dict(details),
            expected_revision,
            {} if expected is None else dict(expected),
        )

    def _write_details_sync(
        self,
        conversation_id: str,
        details: dict[str, object],
        expected_revision: str,
        expected: dict[str, object],
    ) -> ConversationRecord:
        allowed = {"title", "metadata"}
        if not set(details).issubset(allowed) or not set(expected).issubset(allowed):
            raise ValueError("Unsupported conversation record detail")

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    """
                    SELECT payload
                    FROM bot_conversation_records
                    WHERE conversation_id = ?
                    """,
                    (conversation_id,),
                ).fetchone()
                if row is None:
                    raise ConversationConflict(conversation_id)

                record = _RECORD_ADAPTER.validate_json(row[0])
                if record.revision != expected_revision:
                    raise ConversationConflict(conversation_id)
                if any(getattr(record, key) != value for key, value in expected.items()):
                    raise ConversationConflict(conversation_id)

                updated = dataclasses.replace(record, **details)
                connection.execute(
                    """
                    UPDATE bot_conversation_records
                    SET payload = ?
                    WHERE conversation_id = ? AND revision = ?
                    """,
                    (
                        _RECORD_ADAPTER.dump_json(updated),
                        conversation_id,
                        expected_revision,
                    ),
                )
                connection.commit()
                return updated
            except BaseException:
                connection.rollback()
                raise
        finally:
            connection.close()

    async def delete_record(
        self,
        conversation_id: str,
        *,
        expected_revision: str,
    ) -> None:
        await asyncio.to_thread(
            self._delete_record_sync,
            conversation_id,
            expected_revision,
        )

    def _delete_record_sync(
        self,
        conversation_id: str,
        expected_revision: str,
    ) -> None:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    """
                    SELECT revision
                    FROM bot_conversation_records
                    WHERE conversation_id = ?
                    """,
                    (conversation_id,),
                ).fetchone()
                if row is None or row[0] != expected_revision:
                    raise ConversationConflict(conversation_id)

                connection.execute(
                    """
                    DELETE FROM bot_conversation_records
                    WHERE conversation_id = ? AND revision = ?
                    """,
                    (conversation_id, expected_revision),
                )
                self._collect_unreachable_entries(connection)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        finally:
            connection.close()

    @staticmethod
    def _collect_unreachable_entries(connection: sqlite3.Connection) -> None:
        """Delete entries no current conversation head or saved branch can reach."""
        roots: list[str] = []
        rows = connection.execute(
            "SELECT payload FROM bot_conversation_records"
        ).fetchall()
        for row in rows:
            record = _RECORD_ADAPTER.validate_json(row[0])
            if record.head_id is not None:
                roots.append(record.head_id)
            roots.extend(record.branches)

        reachable: set[str] = set()
        pending = roots
        while pending:
            entry_id = pending.pop()
            if entry_id in reachable:
                continue
            row = connection.execute(
                """
                SELECT parent_id
                FROM bot_conversation_entries
                WHERE id = ?
                """,
                (entry_id,),
            ).fetchone()
            if row is None:
                raise sqlite3.DatabaseError(
                    "Conversation record references a missing history entry"
                )
            reachable.add(entry_id)
            if row[0] is not None:
                pending.append(row[0])

        stored_ids = [
            row[0]
            for row in connection.execute(
                "SELECT id FROM bot_conversation_entries"
            ).fetchall()
        ]
        orphan_ids = [(entry_id,) for entry_id in stored_ids if entry_id not in reachable]
        if orphan_ids:
            connection.executemany(
                "DELETE FROM bot_conversation_entries WHERE id = ?",
                orphan_ids,
            )

    async def read_entry(self, entry_id: str) -> ConversationEntry:
        return await asyncio.to_thread(self._read_entry_sync, entry_id)

    def _read_entry_sync(self, entry_id: str) -> ConversationEntry:
        connection = self._connect()
        try:
            row = connection.execute(
                """
                SELECT payload
                FROM bot_conversation_entries
                WHERE id = ?
                """,
                (entry_id,),
            ).fetchone()
            if row is None:
                raise LookupError(entry_id)
            return _ENTRY_ADAPTER.validate_json(row[0])
        finally:
            connection.close()

    async def read_history(
        self,
        head_id: str | None,
        *,
        limit: int | None = None,
    ) -> list[ConversationEntry]:
        if limit is not None and limit < 0:
            raise ValueError("Conversation history limit must not be negative")
        return await asyncio.to_thread(self._read_history_sync, head_id, limit)

    def _read_history_sync(
        self,
        head_id: str | None,
        limit: int | None,
    ) -> list[ConversationEntry]:
        if head_id is None or limit == 0:
            return []

        connection = self._connect()
        try:
            entries: list[ConversationEntry] = []
            entry_id = head_id
            while entry_id is not None and (limit is None or len(entries) < limit):
                row = connection.execute(
                    """
                    SELECT payload, parent_id
                    FROM bot_conversation_entries
                    WHERE id = ?
                    """,
                    (entry_id,),
                ).fetchone()
                if row is None:
                    raise LookupError(entry_id)
                entry = _ENTRY_ADAPTER.validate_json(row[0])
                if entry.parent_id != row[1]:
                    raise sqlite3.DatabaseError(
                        "Conversation entry parent does not match stored index"
                    )
                entries.append(entry)
                entry_id = row[1]
            entries.reverse()
            return entries
        finally:
            connection.close()
