"""A state store manager that uses RocksDB as the backend."""

from __future__ import annotations

import fnmatch
import sys
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from meltano.core.setting_definition import SettingDefinition
from meltano.core.state_store import MeltanoState, StateStoreManager
from rocksdict import Options, Rdict

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

if TYPE_CHECKING:
    from collections.abc import Generator

WRITE_BUFFER_SIZE = SettingDefinition(
    name="state_backend.rocksdb.write_buffer_size",
    label="Writer Buffer Size",
    kind="integer",
    default=67_108_864,  # 64MB
)


class RocksDBStateStoreManager(StateStoreManager):
    """A state store manager that uses RocksDB as the backend."""

    @property
    @override
    def label(self) -> str:
        return "On-disk RocksDB key-value store"  # pragma: no cover

    def __init__(
        self,
        uri: str,
        *,
        write_buffer_size: int | None,
        **kwargs: Any,
    ) -> None:
        """Create a RocksDBStateStoreManager.

        Args:
            uri: The URI to use to connect to the RocksDB database
            write_buffer_size: The size of the write buffer in bytes
            **kwargs: Additional kwargs to pass to the underlying rocksdict.Rdict
        """
        super().__init__(**kwargs)
        self.uri = uri
        self.scheme, self.path = uri.split("://", 1)

        self.write_buffer_size = write_buffer_size

        options = Options()
        if self.write_buffer_size:
            options.set_write_buffer_size(self.write_buffer_size)

        self.db = Rdict(self.path, options=options)

    @override
    def set(self, state: MeltanoState) -> None:
        """Set state for the given state_id.

        Args:
            state: The state to set
        """
        self.db[state.state_id] = {
            "completed": state.completed_state,
            "partial": state.partial_state,
        }

    @override
    def get(self, state_id: str) -> MeltanoState | None:
        """Get state for the given state_id.

        Args:
            state_id: The state_id to get state for

        Returns:
            Dict representing state that would be used in the next run.
        """
        state_dict: dict[str, Any] | None = self.db.get(state_id)
        return (
            MeltanoState(
                state_id=state_id,
                completed_state=state_dict.get("completed", {}),
                partial_state=state_dict.get("partial", {}),
            )
            if state_dict
            else None
        )

    @override
    def delete(self, state_id: str) -> None:
        """Clear state for the given state_id.

        Args:
            state_id: the state_id to clear state for
        """
        self.db.delete(state_id)

    @override
    def get_state_ids(self, pattern: str | None = None) -> list[str]:
        """Get all state_ids available in this state store manager.

        Args:
            pattern: glob-style pattern to filter by

        Returns:
            List of state_ids available in this state store manager.
        """
        return [  # ty: ignore[invalid-explicit-return]
            state_id  # mypy: ignore[misc]
            for state_id in self.db.keys()  # ruff: ignore[in-dict-keys]
            if not pattern
            or fnmatch.fnmatch(state_id, pattern)  # mypy: ignore[type-var]  # ty:ignore[invalid-argument-type]
        ]

    @override
    @contextmanager
    def acquire_lock(
        self,
        state_id: str,
        *,
        retry_seconds: float,
    ) -> Generator[None, None, None]:
        """Acquire a naive lock for the given job's state.

        Args:
            state_id: the state_id to lock
            retry_seconds: the number of seconds to wait before retrying
        """
        yield  # pragma: no cover
