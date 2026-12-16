from app.db.base import Base
from app.models import RefreshToken


def test_all_domain_tables_are_registered() -> None:
    expected_tables = {
        "users",
        "knowledge_bases",
        "documents",
        "document_chunks",
        "ingestion_jobs",
        "conversations",
        "conversation_knowledge_bases",
        "messages",
        "refresh_tokens",
    }

    assert expected_tables.issubset(Base.metadata.tables.keys())


def test_document_foreign_key_exists() -> None:
    document_table = Base.metadata.tables["documents"]

    foreign_key_targets = {
        foreign_key.target_fullname
        for column in document_table.columns
        for foreign_key in column.foreign_keys
    }

    assert "knowledge_bases.id" in foreign_key_targets
    assert "users.id" in foreign_key_targets


def test_conversation_association_has_composite_primary_key() -> None:
    association_table = Base.metadata.tables["conversation_knowledge_bases"]

    primary_key_columns = {column.name for column in association_table.primary_key.columns}

    assert primary_key_columns == {
        "conversation_id",
        "knowledge_base_id",
    }


def test_refresh_token_foreign_key_and_unique_hash() -> None:
    refresh_table = RefreshToken.__table__

    foreign_key_targets = {
        foreign_key.target_fullname
        for column in refresh_table.columns
        for foreign_key in column.foreign_keys
    }

    assert "users.id" in foreign_key_targets
    assert refresh_table.columns.token_hash.unique is True
