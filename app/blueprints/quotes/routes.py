"""Quotes blueprint routes — request flow, taller dashboard, comparison view, atomic accept."""
from __future__ import annotations

from decimal import Decimal

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.quotes import bp
from app.blueprints.quotes.forms import (
    AcceptQuoteForm,
    QuoteRequestForm,
    QuoteResponseForm,
    WorkshopSelectionForm,
)
from app.blueprints.quotes.services import (
    QuoteServiceError,
    accept_quote,
    cancel_quote_request_by_owner,
    create_quote_request,
    get_quote_metrics,
    get_request_for_owner_or_404,
    list_pending_for_taller,
    list_responses_for_request,
    list_user_requests,
    sort_quotes,
    submit_response,
)
from app.blueprints.vehicles.services import (
    get_owned_vehicle_or_404,
    list_user_vehicles,
)
from app.blueprints.workshops.services import (
    get_workshop_for_user,
    search_workshops,
)
from app.extensions import db
from app.models import (
    Quote,
    QuoteRequest,
    QuoteRequestTarget,
    QuoteStatus,
    QRStatus,
    Vehicle,
    Workshop,
)
from app.utils.decorators import approved_required, role_required
from app.utils.images import ImageValidationError


# ============================================================================
# Owner / requester surfaces
# ============================================================================


@bp.get("/quotes")
@login_required
@role_required("usuario")
def index():
    from flask import session

    requests_ = list_user_requests(current_user.id)
    draft = session.get("quote_draft")
    draft_vehicle = None
    if draft and draft.get("vehicle_id"):
        # Resolve vehicle for display; if it no longer exists or isn't owned,
        # treat the draft as stale and clear it so the banner doesn't lie.
        draft_vehicle = db.session.query(Vehicle).filter_by(
            id=int(draft["vehicle_id"]), owner_id=current_user.id
        ).first()
        if not draft_vehicle:
            session.pop("quote_draft", None)
            draft = None
    return render_template(
        "quotes/list.html",
        requests=requests_,
        draft=draft,
        draft_vehicle=draft_vehicle,
    )


@bp.post("/quotes/draft/discard")
@login_required
@role_required("usuario")
def discard_draft():
    from flask import session

    session.pop("quote_draft", None)
    flash("Borrador descartado.", "info")
    return redirect(url_for("quotes.index"))


@bp.route("/quotes/new", methods=["GET", "POST"])
@login_required
@role_required("usuario")
def new():
    """Step 1: vehicle + description + photos.

    On valid POST we redirect to step 2 with the data persisted in the session.
    For htmx requests we swap the form region only, keeping the URL stable.
    """
    form = QuoteRequestForm()
    vehicles = list_user_vehicles(current_user.id)
    form.vehicle_id.choices = [(v.id, f"{v.marca} {v.modelo} {v.anio}") for v in vehicles]

    if not vehicles:
        flash("Necesitás cargar un vehículo antes de pedir una cotización.", "info")
        return redirect(url_for("vehicles.new"))

    pre_vehicle_id = request.args.get("vehicle_id", type=int)
    if request.method == "GET" and pre_vehicle_id:
        form.vehicle_id.data = pre_vehicle_id

    if form.validate_on_submit():
        try:
            vehicle = get_owned_vehicle_or_404(current_user.id, int(form.vehicle_id.data))
        except Exception:
            abort(404)
        # Stash the step-1 payload via signed cookie-backed session.
        from flask import session

        session["quote_draft"] = {
            "vehicle_id": vehicle.id,
            "descripcion": form.descripcion.data.strip(),
            "urgencia": form.urgencia.data,
        }
        return redirect(url_for("quotes.new_step2"))

    return render_template(
        "quotes/new_step1.html", form=form, vehicles=vehicles
    )


@bp.route("/quotes/new/talleres", methods=["GET", "POST"])
@login_required
@role_required("usuario")
def new_step2():
    """Step 2: pick up to 5 talleres via the same search infrastructure as /workshops."""
    from flask import session

    draft = session.get("quote_draft") or {}
    if not draft.get("vehicle_id") or not draft.get("descripcion"):
        return redirect(url_for("quotes.new"))

    sel_form = WorkshopSelectionForm()

    # Pre-select talleres by query string (when the user clicked "agregar" on a card)
    pre_selected = request.args.get("selected", "") or ""

    if sel_form.validate_on_submit():
        try:
            vehicle = get_owned_vehicle_or_404(current_user.id, int(draft["vehicle_id"]))
        except Exception:
            return redirect(url_for("quotes.new"))

        try:
            qr = create_quote_request(
                user_id=current_user.id,
                vehicle=vehicle,
                descripcion=draft["descripcion"],
                urgencia=draft.get("urgencia", "media"),
                target_workshop_ids=sel_form.parsed_target_ids(),
                photos=request.files.getlist("fotos"),
            )
        except ImageValidationError as e:
            flash(str(e), "error")
            return render_template(
                "quotes/new_step2_select_workshops.html",
                form=sel_form,
                workshops=_workshops_for_picker(),
                pre_selected=pre_selected,
                draft=draft,
            ), 400
        except QuoteServiceError as e:
            flash(e.message, "error")
            return render_template(
                "quotes/new_step2_select_workshops.html",
                form=sel_form,
                workshops=_workshops_for_picker(),
                pre_selected=pre_selected,
                draft=draft,
            ), e.status_code

        session.pop("quote_draft", None)
        flash("Solicitud enviada. Te avisamos por email cuando llegue cada respuesta.", "success")
        return redirect(url_for("quotes.detail", request_id=qr.id))

    return render_template(
        "quotes/new_step2_select_workshops.html",
        form=sel_form,
        workshops=_workshops_for_picker(),
        pre_selected=pre_selected,
        draft=draft,
    )


def _workshops_for_picker() -> list[Workshop]:
    """Approved workshops, sorted by rating desc — listed in step 2."""
    rows = list(
        db.session.execute(
            db.select(Workshop)
            .where(Workshop.approved == True)  # noqa: E712
            .order_by(Workshop.rating_avg.desc(), Workshop.nombre.asc())
            .limit(40)
        ).scalars()
    )
    return rows


@bp.get("/quotes/<int:request_id>")
@login_required
@role_required("usuario")
def detail(request_id: int):
    qr = get_request_for_owner_or_404(current_user.id, request_id)
    quotes = list_responses_for_request(qr.id)
    metrics = get_quote_metrics(quotes)
    return render_template(
        "quotes/detail.html", qr=qr, quotes=quotes, metrics=metrics
    )


@bp.get("/quotes/<int:request_id>/compare")
@login_required
@role_required("usuario")
def compare(request_id: int):
    """The DIFERENCIAL view. Renders full page on regular GET, partial fragment for htmx."""
    qr = get_request_for_owner_or_404(current_user.id, request_id)

    sort = (request.args.get("sort") or "precio").strip().lower()
    if sort not in {"precio", "rating", "tiempo", "distancia"}:
        sort = "precio"

    quotes = list_responses_for_request(qr.id)
    # Only ENVIADA quotes are selectable; SELECCIONADA / RECHAZADA appear visually but locked.
    enviadas = [q for q in quotes if q.status == QuoteStatus.ENVIADA]
    sorted_quotes = sort_quotes(list(enviadas), sort=sort)

    metrics = get_quote_metrics(quotes)
    workshops_by_id = {
        w.id: w
        for w in db.session.execute(
            db.select(Workshop).where(Workshop.id.in_([q.workshop_id for q in quotes]))
        ).scalars()
    }
    accept_form = AcceptQuoteForm()

    template = (
        "quotes/_compare_results.html"
        if request.headers.get("HX-Request")
        else "quotes/compare.html"
    )
    return render_template(
        template,
        qr=qr,
        quotes=sorted_quotes,
        all_quotes=quotes,
        metrics=metrics,
        workshops_by_id=workshops_by_id,
        sort=sort,
        accept_form=accept_form,
    )


@bp.post("/quotes/<int:request_id>/accept")
@login_required
@role_required("usuario")
def accept(request_id: int):
    """Atomic acceptance — see services.accept_quote docstring."""
    form = AcceptQuoteForm()
    if not form.validate_on_submit():
        flash("Formulario expirado, intentá de nuevo.", "error")
        return redirect(url_for("quotes.compare", request_id=request_id))

    try:
        order = accept_quote(
            user_id=current_user.id,
            request_id=request_id,
            quote_id=int(form.quote_id.data),
        )
    except QuoteServiceError as e:
        flash(e.message, "error")
        return redirect(url_for("quotes.compare", request_id=request_id))

    flash("¡Cotización aceptada! Te avisamos al taller.", "success")
    return redirect(url_for("quotes.order_created_placeholder", order_id=order.id))


@bp.post("/quotes/<int:request_id>/cancel")
@login_required
@role_required("usuario")
def cancel(request_id: int):
    """Owner cancels their own request before any quote was accepted."""
    try:
        cancel_quote_request_by_owner(request_id=request_id, user_id=current_user.id)
    except QuoteServiceError as e:
        flash(e.message, "error")
        return redirect(url_for("quotes.detail", request_id=request_id))

    flash("Cancelaste la solicitud. Avisamos a los talleres.", "info")
    return redirect(url_for("quotes.index"))


@bp.get("/orders/<int:order_id>/created")
@login_required
@role_required("usuario")
def order_created_placeholder(order_id: int):
    """Placeholder until Lote 6 ships /checkout/<order_id>.

    Renders the post-acceptance summary, surfaces the winning quote's
    ``repuestos_sugeridos`` so the usuario can hop to ``/parts?q=<nombre>`` and
    pick providers, and shows the items already attached to the order.
    """
    from app.models import Order, Quote

    order = db.session.get(Order, order_id)
    if not order or order.user_id != current_user.id:
        abort(404)

    suggested_parts: list[dict] = []
    if order.quote_id:
        winner = db.session.get(Quote, order.quote_id)
        if winner and winner.repuestos_sugeridos:
            suggested_parts = [
                s for s in winner.repuestos_sugeridos if isinstance(s, dict) and s.get("nombre")
            ]

    return render_template(
        "quotes/order_created.html",
        order=order,
        suggested_parts=suggested_parts,
    )


# ============================================================================
# Taller surfaces
# ============================================================================


@bp.get("/dashboard/quotes")
@login_required
@role_required("taller")
@approved_required
def taller_pending():
    workshop = get_workshop_for_user(current_user.id)
    if not workshop:
        flash("Necesitás completar el perfil del taller primero.", "info")
        return redirect(url_for("workshops.edit_profile"))

    page = max(1, request.args.get("page", default=1, type=int) or 1)
    result = list_pending_for_taller(workshop.id, page=page)
    return render_template(
        "dashboard/quotes_pending.html", result=result, workshop=workshop
    )


@bp.route("/quotes/<int:request_id>/respond", methods=["GET", "POST"])
@login_required
@role_required("taller")
@approved_required
def respond(request_id: int):
    workshop = get_workshop_for_user(current_user.id)
    if not workshop:
        abort(403)

    qr = db.session.get(QuoteRequest, request_id)
    if not qr:
        abort(404)

    target = db.session.execute(
        db.select(QuoteRequestTarget).where(
            QuoteRequestTarget.request_id == qr.id,
            QuoteRequestTarget.workshop_id == workshop.id,
        )
    ).scalar_one_or_none()
    if not target:
        abort(403)

    if request.method == "GET" and not target.viewed_at:
        from datetime import datetime, timezone

        target.viewed_at = datetime.now(timezone.utc)
        db.session.commit()

    form = QuoteResponseForm()

    if form.validate_on_submit():
        try:
            submit_response(
                workshop=workshop,
                request=qr,
                precio=Decimal(str(form.precio_estimado.data)),
                descripcion=form.descripcion_trabajo.data,
                tiempo_dias=int(form.tiempo_estimado_dias.data),
                repuestos=form.parsed_repuestos(),
            )
        except QuoteServiceError as e:
            flash(e.message, "error")
            return render_template("quotes/respond.html", form=form, qr=qr, workshop=workshop), e.status_code

        flash("Cotización enviada al cliente.", "success")
        return redirect(url_for("quotes.taller_pending"))

    return render_template("quotes/respond.html", form=form, qr=qr, workshop=workshop)
