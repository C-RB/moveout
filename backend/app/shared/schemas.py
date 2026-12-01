from pydantic import BaseModel


class PaginationOut(BaseModel):
    next_cursor: str | None
    has_more: bool

    @classmethod
    def after(cls, next_cursor: str | None) -> "PaginationOut":
        return cls(next_cursor=next_cursor, has_more=next_cursor is not None)
