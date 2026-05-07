"""Checkout routes — SIMULATED payment for Perú PMV.

The `/checkout` blueprint is normal CSRF-protected (no exemption). There is
no webhook receiver in this lote — the real gateway integration ships
post-PMV. Routes:

  GET  /checkout/<order_id>                  review page (review.html)
  POST /checkout/<order_id>/pay-simulated    runs process_simulated_payment
  GET  /checkout/<order_id>/success          confirmation with spring checkmark
  GET  /checkout/<order_id>/failure          generic failure (kept for future
                                             real gateway; PMV mock never lands
                                             here automatically)
"""
from __future__ import annotations

from flask import flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.blueprints.checkout import bp
from app.blueprints.checkout.forms import SimulatedPayForm
from app.blueprints.checkout.services import (
    CheckoutServiceError,
    get_order_for_owner_or_404,
    get_simulated_transaction,
    process_simulated_payment,
)
from app.models import OrderStatus
from app.utils.decorators import role_required


@bp.get("/<int:order_id>")
@login_required
@role_required("usuario")
def review(order_id: int):
    """Review page — order summary + simulated-pay CTA."""
    order = get_order_for_owner_or_404(user_id=current_user.id, order_id=order_id)
    if order.status != OrderStatus.CREADA:
        # Already paid or cancelled — bounce to the most appropriate place.
        if order.status == OrderStatus.PAGADA:
            return redirect(url_for("checkout.success", order_id=order.id))
        flash("Este pedido ya no admite pago.", "info")
        return redirect(url_for("quotes.index"))

    form = SimulatedPayForm()
    return render_template("checkout/review.html", order=order, form=form)


@bp.post("/<int:order_id>/pay-simulated")
@login_required
@role_required("usuario")
def pay_simulated(order_id: int):
    """Run the simulated payment — atomic stock+reservation+order flip."""
    order = get_order_for_owner_or_404(user_id=current_user.id, order_id=order_id)
    form = SimulatedPayForm()

    if not form.validate_on_submit():
        flash("Formulario expirado, intentá de nuevo.", "error")
        return redirect(url_for("checkout.review", order_id=order.id))

    try:
        process_simulated_payment(order_id=order.id, usuario=current_user)
    except CheckoutServiceError as e:
        flash(e.message, "error")
        return redirect(url_for("checkout.review", order_id=order.id))

    flash("Pago confirmado (simulado).", "success")
    return redirect(url_for("checkout.success", order_id=order.id))


@bp.get("/<int:order_id>/success")
@login_required
@role_required("usuario")
def success(order_id: int):
    """Success page with a spring-animated checkmark."""
    order = get_order_for_owner_or_404(user_id=current_user.id, order_id=order_id)
    transaction = get_simulated_transaction(order)
    return render_template(
        "checkout/success.html", order=order, transaction=transaction
    )


@bp.get("/<int:order_id>/failure")
@login_required
@role_required("usuario")
def failure(order_id: int):
    """Generic failure page. Currently unreachable from the simulated flow.

    Kept intentionally so the real gateway integration (post-PMV) can land here
    without further template churn.
    """
    order = get_order_for_owner_or_404(user_id=current_user.id, order_id=order_id)
    return render_template("checkout/failure.html", order=order)
