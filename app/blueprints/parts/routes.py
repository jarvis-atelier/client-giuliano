"""Parts blueprint routes — public search/detail, tienda dashboard CRUD,
suggest→consult→choose flow, admin canonical-part creation."""
from __future__ import annotations

from decimal import Decimal

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.parts import bp
from app.blueprints.parts.forms import (
    DeleteListingForm,
    PartForm,
    PartListingForm,
    PartsSearchForm,
    RemovePartFromOrderForm,
    SelectListingForm,
)
from app.blueprints.parts.services import (
    PartServiceError,
    add_part_to_order,
    admin_create_canonical_part,
    create_listing,
    delete_listing,
    get_available_stock,
    get_owned_listing_or_404,
    get_part_or_404,
    is_owner_of_active_order,
    list_active_orders_for_user,
    list_listings_for_store,
    remove_part_item_from_order,
    search_parts,
    update_listing,
)
from app.extensions import db
from app.models import Part, Role, Store
from app.utils.decorators import admin_required, approved_required, role_required
from app.utils.images import ImageValidationError


# ============================================================================
# Public — search + detail
# ============================================================================


@bp.get("/parts")
def search():
    """Public parts search. Filters by ``q`` (FTS5), marca, modelo, año, page."""
    form = PartsSearchForm(request.args)

    q = (request.args.get("q") or "").strip() or None
    marca = (request.args.get("marca") or "").strip() or None
    modelo = (request.args.get("modelo") or "").strip() or None
    anio_raw = request.args.get("anio")
    anio = None
    if anio_raw:
        try:
            anio = int(anio_raw)
        except (TypeError, ValueError):
            anio = None
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1

    result = search_parts(
        query=q, marca=marca, modelo=modelo, anio=anio, page=page
    )

    # Pre-compute available stock for each card so the template stays dumb.
    cards = []
    for part in result["entries"]:
        cards.append(
            {
                "part": part,
                "available": get_available_stock(part),
            }
        )
    result["cards"] = cards

    template = (
        "parts/_search_results.html"
        if request.headers.get("HX-Request")
        else "parts/search.html"
    )
    return render_template(
        template,
        form=form,
        result=result,
        q=q or "",
        marca=marca or "",
        modelo=modelo or "",
        anio=anio_raw or "",
    )


@bp.get("/parts/<int:part_id>")
def detail(part_id: int):
    """Public detail for a single Part listing.

    PMV: a Part IS a tienda's listing — there is no fan-out across multiple
    tiendas for the same canonical part. The "listings" concept the spec
    mentions collapses to "this single tienda's offer". We still render the
    page in a list-shaped layout so it can later expand to multiple sellers.
    """
    part = get_part_or_404(part_id)
    available = get_available_stock(part)
    select_form = SelectListingForm()

    active_order = None
    order_id = request.args.get("order_id", type=int)
    if order_id and current_user.is_authenticated:
        active_order = is_owner_of_active_order(current_user.id, order_id)

    user_active_orders = []
    if current_user.is_authenticated and not active_order:
        user_active_orders = list_active_orders_for_user(current_user.id)

    return render_template(
        "parts/detail.html",
        part=part,
        available=available,
        select_form=select_form,
        active_order=active_order,
        user_active_orders=user_active_orders,
    )


@bp.post("/parts/<int:part_id>/select")
@login_required
@role_required("usuario")
def select(part_id: int):
    """Add this Part to an existing Order (the 'cart' is the Order from Lote 4)."""
    form = SelectListingForm()
    if not form.validate_on_submit():
        flash("Formulario expirado, intentá de nuevo.", "error")
        return redirect(url_for("parts.detail", part_id=part_id))

    try:
        order_id = int(form.order_id.data)
    except (TypeError, ValueError):
        flash("Falta indicar a qué orden agregarlo.", "error")
        return redirect(url_for("parts.detail", part_id=part_id))

    order = is_owner_of_active_order(current_user.id, order_id)
    if order is None:
        flash("No podés agregar repuestos a esa orden.", "error")
        return redirect(url_for("parts.detail", part_id=part_id))

    part = get_part_or_404(part_id)
    try:
        add_part_to_order(user_id=current_user.id, order=order, part=part, quantity=1)
    except PartServiceError as e:
        flash(e.message, "error")
        return redirect(url_for("parts.detail", part_id=part_id, order_id=order_id)), e.status_code

    flash("Repuesto agregado a tu pedido.", "success")
    # Lote 6 ships /checkout/<order_id>; for now the placeholder is in quotes.
    return redirect(url_for("quotes.order_created_placeholder", order_id=order.id))


@bp.post("/orders/<int:order_id>/items/<int:item_id>/remove")
@login_required
@role_required("usuario")
def remove_item(order_id: int, item_id: int):
    form = RemovePartFromOrderForm()
    if not form.validate_on_submit():
        flash("Formulario expirado, intentá de nuevo.", "error")
        return redirect(url_for("quotes.order_created_placeholder", order_id=order_id))

    order = is_owner_of_active_order(current_user.id, order_id)
    if order is None:
        abort(404)

    try:
        remove_part_item_from_order(user_id=current_user.id, order=order, item_id=item_id)
    except PartServiceError as e:
        flash(e.message, "error")
        return redirect(url_for("quotes.order_created_placeholder", order_id=order_id)), e.status_code

    flash("Repuesto quitado del pedido.", "success")
    return redirect(url_for("quotes.order_created_placeholder", order_id=order_id))


# ============================================================================
# Tienda dashboard — manage own listings
# ============================================================================


def _store_for_current_user() -> Store:
    """Resolve the Store row owned by ``current_user`` or 403 if none."""
    store = db.session.execute(
        db.select(Store).where(Store.user_id == current_user.id)
    ).scalar_one_or_none()
    if not store:
        abort(403)
    return store


@bp.get("/dashboard/parts/listings")
@login_required
@role_required("tienda")
@approved_required
def dashboard_listings():
    store = _store_for_current_user()
    listings = list_listings_for_store(store)
    return render_template(
        "dashboard/parts_listings.html",
        store=store,
        listings=listings,
        delete_form=DeleteListingForm(),
    )


@bp.route("/dashboard/parts/listings/new", methods=["GET", "POST"])
@login_required
@role_required("tienda")
@approved_required
def dashboard_listing_new():
    store = _store_for_current_user()
    form = PartListingForm()

    if form.validate_on_submit():
        try:
            create_listing(
                store=store,
                data=form.data,
                foto=request.files.get(form.foto.name),
            )
        except ImageValidationError as e:
            flash(str(e), "error")
            return render_template("dashboard/parts_listing_form.html", form=form, mode="new"), 400
        except PartServiceError as e:
            flash(e.message, "error")
            return (
                render_template("dashboard/parts_listing_form.html", form=form, mode="new"),
                e.status_code,
            )

        flash("Repuesto publicado.", "success")
        return redirect(url_for("parts.dashboard_listings"))

    return render_template("dashboard/parts_listing_form.html", form=form, mode="new")


@bp.route("/dashboard/parts/listings/<int:listing_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("tienda")
@approved_required
def dashboard_listing_edit(listing_id: int):
    store = _store_for_current_user()
    listing = get_owned_listing_or_404(store=store, listing_id=listing_id)
    form = PartListingForm()

    if request.method == "GET":
        form.nombre.data = listing.nombre
        form.marca.data = listing.marca
        form.modelo_compatible.data = listing.modelo_compatible
        form.anio_compat_min.data = listing.anio_compat_min
        form.anio_compat_max.data = listing.anio_compat_max
        form.codigo_oem.data = listing.codigo_oem
        form.sku.data = listing.sku
        form.precio.data = listing.precio
        form.stock.data = listing.stock
        form.dias_entrega.data = listing.dias_entrega
        form.descripcion.data = listing.descripcion
        form.observaciones.data = listing.observaciones
        form.active.data = listing.active

    if form.validate_on_submit():
        try:
            update_listing(
                listing=listing,
                data=form.data,
                foto=request.files.get(form.foto.name),
            )
        except ImageValidationError as e:
            flash(str(e), "error")
            return render_template(
                "dashboard/parts_listing_form.html", form=form, mode="edit", listing=listing
            ), 400
        except PartServiceError as e:
            flash(e.message, "error")
            return (
                render_template(
                    "dashboard/parts_listing_form.html",
                    form=form,
                    mode="edit",
                    listing=listing,
                ),
                e.status_code,
            )
        flash("Repuesto actualizado.", "success")
        return redirect(url_for("parts.dashboard_listings"))

    return render_template(
        "dashboard/parts_listing_form.html", form=form, mode="edit", listing=listing
    )


@bp.post("/dashboard/parts/listings/<int:listing_id>/delete")
@login_required
@role_required("tienda")
@approved_required
def dashboard_listing_delete(listing_id: int):
    form = DeleteListingForm()
    if not form.validate_on_submit():
        flash("Formulario expirado, intentá de nuevo.", "error")
        return redirect(url_for("parts.dashboard_listings"))

    store = _store_for_current_user()
    listing = get_owned_listing_or_404(store=store, listing_id=listing_id)
    delete_listing(listing)
    flash("Repuesto eliminado.", "success")
    return redirect(url_for("parts.dashboard_listings"))


# ============================================================================
# Admin — canonical parts (minimal UI; full admin in Lote 8)
# ============================================================================


@bp.route("/admin/parts/new", methods=["GET", "POST"])
@login_required
@admin_required
def admin_part_new():
    form = PartForm()
    stores = list(
        db.session.execute(
            db.select(Store).where(Store.approved == True).order_by(Store.nombre)  # noqa: E712
        ).scalars()
    )

    if request.method == "POST":
        if not stores:
            flash("Aún no hay tiendas aprobadas. Aprobá una tienda primero.", "error")
            return render_template("admin/parts_new.html", form=form, stores=stores), 409

        # Admin chooses the host store via a hidden field in the form.
        store_id = request.form.get("store_id", type=int)
        host = next((s for s in stores if s.id == store_id), stores[0])

        if form.validate_on_submit():
            try:
                part = admin_create_canonical_part(
                    admin_user_id=current_user.id,
                    store=host,
                    data={
                        "nombre": form.nombre.data,
                        "marca": form.marca.data,
                        "modelo_compatible": form.modelo_compatible.data,
                        "anio_compat_min": form.anio_compat_min.data,
                        "anio_compat_max": form.anio_compat_max.data,
                        "codigo_oem": form.codigo_oem.data,
                        "descripcion": form.descripcion.data,
                        "precio": Decimal("1.00"),
                    },
                    foto=request.files.get(form.foto.name),
                )
            except ImageValidationError as e:
                flash(str(e), "error")
                return render_template("admin/parts_new.html", form=form, stores=stores), 400
            except PartServiceError as e:
                flash(e.message, "error")
                return (
                    render_template("admin/parts_new.html", form=form, stores=stores),
                    e.status_code,
                )

            flash(
                "Repuesto canónico creado (oculto del catálogo hasta que la tienda lo active).",
                "success",
            )
            return redirect(url_for("parts.admin_part_new"))

    return render_template("admin/parts_new.html", form=form, stores=stores)
