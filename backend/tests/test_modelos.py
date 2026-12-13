import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import CV, Application, Offer, User


def _usuario():
    user = User(email="a@e.com")
    user.set_password("contrasena-segura")
    db.session.add(user)
    db.session.commit()
    return user


def test_oferta_unica_por_fuente_e_id_externo(app):
    db.session.add(Offer(source="adzuna", external_id="123", title="A"))
    db.session.commit()
    db.session.add(Offer(source="adzuna", external_id="123", title="B"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    # Mismo id externo en otra fuente sí es válido.
    db.session.add(Offer(source="infojobs", external_id="123", title="C"))
    db.session.commit()


def test_modalidad_desconocida_por_defecto(app):
    offer = Offer(source="demo", external_id="1", title="A")
    db.session.add(offer)
    db.session.commit()
    assert offer.modality == "desconocida"


def test_cambiar_borrador_invalida_la_aprobacion(app):
    user = _usuario()
    cv = CV(user_id=user.id, filename="cv.pdf", text="texto", sections={})
    offer = Offer(source="demo", external_id="1", title="A")
    db.session.add_all([cv, offer])
    db.session.flush()
    solicitud = Application(user_id=user.id, cv_id=cv.id, offer_id=offer.id, draft_text="v1")
    db.session.add(solicitud)
    db.session.commit()

    solicitud.approve(solicitud.draft_version)
    assert solicitud.is_approved
    assert solicitud.approved_text == "v1"

    solicitud.update_draft("v2", [])
    assert not solicitud.is_approved
    assert solicitud.approved_text is None
    assert solicitud.draft_version == 2
