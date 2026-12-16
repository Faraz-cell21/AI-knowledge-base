from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

# JSONB on PostgreSQL, plain JSON elsewhere (e.g. the SQLite test database).
PortableJSONB = JSON().with_variant(JSONB(), "postgresql")

# Unprocessed chunks from before the embedding migration have SQL NULL vectors.
NullableJSONB = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
