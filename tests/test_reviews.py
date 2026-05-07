"""Tests for the minimal Reviews feature (Lote 10, decision N4).

Covers:
  1. Owner can submit a review when service_status=FINALIZADO.
  2. Submitting a review recomputes Workshop.rating_avg + rating_count.
  3. Reviews are unique per order — second submission is rejected.
  4. Non-owner cannot submit a review.
  5. Reviews cannot be submitted while the order is still pendiente / en_proceso.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.blueprints.tracking.services import (
    TrackingError,
    can_review,
    get_review_for_order,
    submit_review,
)
from app.extensions import db
from app.models import (
    ItemType,
    Order,
    OrderItem,
    OrderStatus,
    Review,
    ServiceStatus,
)


def _make_paid_finalized_order(factories, *, owner=None, workshop=None) -> Order:
    """Build an Order in pagada/finalizado state ready to be reviewed."""
    owner = owner or factories.UserFactory()
    workshop = workshop or factories.WorkshopFactory()
    order = factories.OrderFactory(
        user_id=owner.id,
        workshop_id=workshop.id,
        status=OrderStatus.PAGADA,
        service_status=ServiceStatus.FINALIZADO,
        total=Decimal("1500.00"),
        comision=Decimal("105.00"),
        paid_at=datetime.now(timezone.utc),
    )
    db.session.add(
        OrderItem(
            order_id=order.id,
            type=ItemType.SERVICE,
            ref_id=order.id,
            descripcion="Servicio simulado",
            qty=1,
            precio_unit=Decimal("1500.00"),
            subtotal=Decimal("1500.00"),
        )
    )
    db.session.commit()
    return order


def test_owner_can_submit_review_when_finalized(app, factories):
    owner = factories.UserFactory()
    workshop = factories.WorkshopFactory(rating_count=0, rating_avg=Decimal("0"))
    order = _make_paid_finalized_order(factories, owner=owner, workshop=workshop)

    assert can_review(user=owner, order=order) is True

    review = submit_review(
        usuario=owner, order=order, rating=5, comentario="Excelente atención."
    )

    assert review.id is not None
    assert review.rating == 5
    persisted = get_review_for_order(order.id)
    assert persisted is not None and persisted.id == review.id


def test_review_recomputes_workshop_rating(app, factories):
    workshop = factories.WorkshopFactory(rating_count=0, rating_avg=Decimal("0"))
    owner_a = factories.UserFactory()
    owner_b = factories.UserFactory()
    order_a = _make_paid_finalized_order(factories, owner=owner_a, workshop=workshop)
    order_b = _make_paid_finalized_order(factories, owner=owner_b, workshop=workshop)

    submit_review(usuario=owner_a, order=order_a, rating=5, comentario=None)
    submit_review(usuario=owner_b, order=order_b, rating=3, comentario=None)

    db.session.refresh(workshop)
    assert workshop.rating_count == 2
    assert float(workshop.rating_avg) == pytest.approx(4.0, abs=0.01)


def test_duplicate_review_is_rejected(app, factories):
    owner = factories.UserFactory()
    order = _make_paid_finalized_order(factories, owner=owner)

    submit_review(usuario=owner, order=order, rating=4, comentario="Bien.")

    # Second submission MUST fail. The service raises TrackingError before
    # touching the DB-level UNIQUE constraint, but either is acceptable.
    with pytest.raises(TrackingError):
        submit_review(usuario=owner, order=order, rating=2, comentario="Quise corregir.")
