from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

# JSONB on PostgreSQL, plain JSON elsewhere (e.g. the SQLite test database).
PortableJSONB = JSON().with_variant(JSONB(), "postgresql")
