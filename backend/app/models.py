"""Modelos de datos de Encaja.

- User: cuenta con correo único y hash de contraseña.
- CV: texto extraído de un PDF. Pertenece a un usuario y nunca se modifica al
  adaptarlo; cada subida crea una versión nueva.
- Offer: oferta normalizada de Adzuna, InfoJobs o la demostración. La pareja
  (source, external_id) evita duplicados. No guarda puntuación: el encaje se
  calcula por búsqueda.
- Dismissal: descarte de una oferta por parte de un usuario concreto.
- Application: preparación de candidatura (usuario + versión de CV + oferta).
  Guarda borrador, cambios y versión aprobada. Una descarga no implica envío.
"""

from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def ahora():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)

    cvs = db.relationship("CV", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        # El hash nunca sale del servidor.
        return {"id": self.id, "email": self.email}


class CV(db.Model):
    __tablename__ = "cvs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    text = db.Column(db.Text, nullable=False)
    sections = db.Column(db.JSON, nullable=False, default=dict)
    version = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)

    user = db.relationship("User", back_populates="cvs")

    def to_dict(self):
        return {
            "id": self.id,
            "filename": self.filename,
            "text": self.text,
            "sections": self.sections,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
        }


class Offer(db.Model):
    __tablename__ = "offers"
    __table_args__ = (
        db.UniqueConstraint("source", "external_id", name="uq_offer_source_external"),
    )

    MODALIDAD_DESCONOCIDA = "desconocida"

    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(30), nullable=False)  # adzuna | infojobs | himalayas | demo
    external_id = db.Column(db.String(120), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    company = db.Column(db.String(255), nullable=False, default="")
    location = db.Column(db.String(255), nullable=False, default="")
    modality = db.Column(db.String(30), nullable=False, default=MODALIDAD_DESCONOCIDA)
    description = db.Column(db.Text, nullable=False, default="")
    url = db.Column(db.String(1000), nullable=False, default="")
    fetched_at = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "source": self.source,
            "external_id": self.external_id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "modality": self.modality,
            "description": self.description,
            "url": self.url,
        }


class Dismissal(db.Model):
    __tablename__ = "dismissals"
    __table_args__ = (
        db.UniqueConstraint("user_id", "offer_id", name="uq_dismissal_user_offer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    offer_id = db.Column(db.Integer, db.ForeignKey("offers.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)


class Application(db.Model):
    __tablename__ = "applications"

    ESTADO_BORRADOR = "borrador"
    ESTADO_APROBADA = "aprobada"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    cv_id = db.Column(db.Integer, db.ForeignKey("cvs.id"), nullable=False)
    offer_id = db.Column(db.Integer, db.ForeignKey("offers.id"), nullable=False)

    # Borrador generado (o editado). Cada cambio incrementa draft_version.
    draft_text = db.Column(db.Text, nullable=False, default="")
    changes = db.Column(db.JSON, nullable=False, default=list)
    draft_version = db.Column(db.Integer, nullable=False, default=1)
    # Una aprobación concurrente no puede sobrescribir un borrador más reciente.
    __mapper_args__ = {"version_id_col": draft_version, "version_id_generator": False}

    # Contenido aprobado por el usuario: es lo único que se exporta a PDF.
    approved_text = db.Column(db.Text, nullable=True)
    approved_version = db.Column(db.Integer, nullable=True)
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    status = db.Column(db.String(20), nullable=False, default=ESTADO_BORRADOR)
    created_at = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=ahora, onupdate=ahora, nullable=False
    )

    cv = db.relationship("CV")
    offer = db.relationship("Offer")

    def update_draft(self, text: str, changes: list) -> None:
        """Cambiar el borrador invalida cualquier aprobación anterior."""
        self.draft_text = text
        self.changes = changes
        self.draft_version += 1
        self.approved_text = None
        self.approved_version = None
        self.approved_at = None
        self.status = self.ESTADO_BORRADOR

    def approve(self, version: int) -> None:
        self.approved_text = self.draft_text
        self.approved_version = version
        self.approved_at = ahora()
        self.status = self.ESTADO_APROBADA

    @property
    def is_approved(self) -> bool:
        return (
            self.status == self.ESTADO_APROBADA
            and self.approved_version == self.draft_version
            and bool(self.approved_text)
            and self.approved_text == self.draft_text
        )

    def to_dict(self):
        return {
            "id": self.id,
            "cv_id": self.cv_id,
            "offer_id": self.offer_id,
            "draft_text": self.draft_text,
            "changes": self.changes,
            "draft_version": self.draft_version,
            "approved_version": self.approved_version,
            "status": self.status,
        }
