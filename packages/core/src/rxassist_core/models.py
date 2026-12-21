from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column, relationship

from rxassist_core.database import Base


class Medication(Base):
    """An active ingredient as RxNorm identifies it, such as metformin."""

    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    rxcui: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)


class Label(Base):
    """One manufacturer's label. Its DailyMed set ID stays the same across versions."""

    __tablename__ = "labels"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    set_id: Mapped[UUID] = mapped_column(unique=True)

    versions: Mapped[list["LabelVersion"]] = relationship(back_populates="label")


class LabelVersion(Base):
    """A published version of a label. Rows are never changed after they are stored."""

    __tablename__ = "label_versions"
    __table_args__ = (
        UniqueConstraint("label_id", "version"),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("length(content_hash) = 64", name="content_hash_is_sha256"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    label_id: Mapped[int] = mapped_column(ForeignKey("labels.id"))
    version: Mapped[int]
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
