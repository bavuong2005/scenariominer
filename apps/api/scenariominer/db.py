from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def ensure_schema(bind=None) -> None:
    """`create_all` + nâng cấp cộng thêm cho volume PostgreSQL cũ (chưa có migration tool).

    Chỉ thêm cột nullable còn thiếu và bỏ NOT NULL ở cột model đã chuyển sang nullable; không xóa/đổi kiểu cột.
    """
    bind = bind or engine
    Base.metadata.create_all(bind)
    if bind.dialect.name != "postgresql":
        return
    insp = inspect(bind)
    with bind.begin() as conn:
        for table in Base.metadata.sorted_tables:
            existing = {c["name"]: c for c in insp.get_columns(table.name)}
            for col in table.columns:
                current = existing.get(col.name)
                if current is None and col.nullable:
                    ddl_type = col.type.compile(dialect=bind.dialect)
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN IF NOT EXISTS "{col.name}" {ddl_type}'))
                elif current is not None and col.nullable and not current["nullable"] and not col.primary_key:
                    conn.execute(text(f'ALTER TABLE "{table.name}" ALTER COLUMN "{col.name}" DROP NOT NULL'))
