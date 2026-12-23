"""The decided connections, in memory. In v1 they are lost on restart."""

from app.models import ConnectionRecord


class ConnectionStore:
    def __init__(self) -> None:
        self._records: dict[str, ConnectionRecord] = {}

    def add(self, record: ConnectionRecord) -> None:
        self._records[record.connection_id] = record

    def get(self, connection_id: str) -> ConnectionRecord | None:
        return self._records.get(connection_id)
