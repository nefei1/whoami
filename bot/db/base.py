from datetime import datetime
from typing import Any

from sqlalchemy import ARRAY, BIGINT, JSON, DateTime, func
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class JSONInt(TypeDecorator):
    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if isinstance(value, dict):
            return {str(k): v for k, v in value.items()}
        return value

    def process_result_value(self, value, dialect):
        if isinstance(value, dict):
            try:
                return {int(k): v for k, v in value.items()}
            except ValueError:
                return value
        return value


class Base(DeclarativeBase):
    create_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
    type_annotation_map = {
        dict[int, Any]: MutableDict.as_mutable(JSONInt),
        dict[Any, Any]: MutableDict.as_mutable(JSON),
        list[int]: MutableList.as_mutable(ARRAY(BIGINT)),
    }