from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, TIMESTAMP, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from rxassist_core.database import Base
from rxassist_core.retrieval.embedding import EMBEDDING_DIMENSIONS


class Medication(Base):
    """An active ingredient as RxNorm identifies it, such as metformin."""

    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    rxcui: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    # Brands that contain this ingredient alone, such as Zoloft for sertraline.
    brand_names: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")


class LabelCategory(StrEnum):
    PRESCRIPTION = "prescription"
    OTC = "otc"
    """Over the counter: sold without a prescription."""


class Label(Base):
    """One manufacturer's label. Its DailyMed set ID stays the same across versions."""

    __tablename__ = "labels"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    set_id: Mapped[UUID] = mapped_column(unique=True)

    versions: Mapped[list["LabelVersion"]] = relationship(back_populates="label")


class LabelVersion(Base):
    """A published version of a label. Only reparsing.py changes a row after it is stored."""

    __tablename__ = "label_versions"
    __table_args__ = (
        UniqueConstraint("label_id", "version"),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("category IN ('prescription', 'otc')", name="category_known"),
        CheckConstraint("length(content_hash) = 64", name="content_hash_is_sha256"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    label_id: Mapped[int] = mapped_column(ForeignKey("labels.id"))
    version: Mapped[int]
    category: Mapped[LabelCategory] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    manufacturer: Mapped[str] = mapped_column(Text)
    effective_date: Mapped[date]
    source_url: Mapped[str] = mapped_column(Text)
    # The original bytes, so that any passage can be checked against its source.
    source_xml: Mapped[bytes] = mapped_column(deferred=True)
    content_hash: Mapped[str] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))

    label: Mapped[Label] = relationship(back_populates="versions")
    products: Mapped[list["Product"]] = relationship(order_by="Product.position")
    sections: Mapped[list["Section"]] = relationship(order_by="Section.position")


class ProductMedication(Base):
    """Links a product to each active ingredient. Combination products have several."""

    __tablename__ = "product_medications"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    medication_id: Mapped[int] = mapped_column(
        ForeignKey("medications.id"), primary_key=True, index=True
    )


class Product(Base):
    """A specific product on a label: one form and strength with its own NDC code."""

    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("label_version_id", "position"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    label_version_id: Mapped[int] = mapped_column(ForeignKey("label_versions.id"))
    position: Mapped[int]
    ndc: Mapped[str | None] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    generic_name: Mapped[str | None] = mapped_column(Text)
    dosage_form: Mapped[str | None] = mapped_column(Text)
    strength: Mapped[str | None] = mapped_column(Text)
    routes: Mapped[list[str]] = mapped_column(ARRAY(Text))

    medications: Mapped[list[Medication]] = relationship(secondary="product_medications")


class Section(Base):
    """A section of one label version. Positions follow the order of the document."""

    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("label_version_id", "position"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    label_version_id: Mapped[int] = mapped_column(ForeignKey("label_versions.id"))
    position: Mapped[int]
    parent_position: Mapped[int | None]
    depth: Mapped[int]
    loinc_code: Mapped[str | None] = mapped_column(Text, index=True)
    number: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)


class Chunk(Base):
    """A passage of a section, prepared for search. Can be rebuilt from the sections."""

    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("section_id", "position"),
        CheckConstraint("start_offset >= 0 AND end_offset > start_offset", name="offsets_valid"),
        Index("ix_chunks_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id"))
    position: Mapped[int]
    # Where the passage is in the section text, so that it can be checked and highlighted.
    start_offset: Mapped[int]
    end_offset: Mapped[int]
    context: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS), deferred=True)
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', context || ' ' || text)", persisted=True),
        deferred=True,
    )
    index_version: Mapped[str] = mapped_column(Text)


class IngestionAttempt(Base):
    """The outcome of each attempt to load a label, including failures."""

    __tablename__ = "ingestion_attempts"
    __table_args__ = (
        CheckConstraint("status IN ('stored', 'unchanged', 'failed')", name="status_known"),
        CheckConstraint("(status = 'failed') = (error IS NOT NULL)", name="error_when_failed"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    set_id: Mapped[UUID] = mapped_column(index=True)
    version: Mapped[int | None]
    status: Mapped[str] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )


class ModelCall(Base):
    """One request to a model and its cost. Never holds the question or the answer."""

    __tablename__ = "model_calls"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    purpose: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    # "started" until the call ends, then the company's word for how it ended, or "rejected".
    outcome: Mapped[str] = mapped_column(Text, server_default="started")
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    # The highest possible cost until the real one is known.
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    duration_ms: Mapped[int | None]
    started_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), index=True
    )


class Store(Base):
    """A drugstore or supermarket of a chain. The whole table is replaced by each load."""

    __tablename__ = "stores"
    __table_args__ = (UniqueConstraint("chain", "source_id"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    chain: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float]
    longitude: Mapped[float]
