from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.workshops import bp
from app.blueprints.workshops.forms import WorkshopProfileForm, WorkshopSearchForm
from app.blueprints.workshops.services import (
    get_workshop_by_slug,
    get_workshop_for_user,
    list_services,
    search_workshops,
    upsert_workshop_profile,
)
from app.utils.decorators import approved_required, role_required
from app.utils.geo import geocode_address
from app.utils.images import ImageValidationError


@bp.get("/workshops")
def index():
    form = WorkshopSearchForm(request.args)

    query = (request.args.get("q") or "").strip() or None
    address = (request.args.get("address") or "").strip() or None
    raw_lat = request.args.get("lat")
    raw_lng = request.args.get("lng")
    radius = request.args.get("radius") or "10"
    sort = request.args.get("sort") or "distance_asc"
    min_rating = request.args.get("min_rating") or None
    services_raw = request.args.get("services") or ""
    services = [s for s in services_raw.split(",") if s]

    try:
        radius_km = float(radius)
    except (TypeError, ValueError):
        radius_km = 10.0

    lat = lng = None
    try:
        if raw_lat and raw_lng:
            lat = float(raw_lat)
            lng = float(raw_lng)
    except (TypeError, ValueError):
        lat = lng = None

    if (lat is None or lng is None) and address:
        coords = geocode_address(address)
        if coords:
            lat, lng = coords

    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1

    min_rating_val = None
    if min_rating:
        try:
            min_rating_val = float(min_rating)
        except (TypeError, ValueError):
            min_rating_val = None

    result = search_workshops(
        query=query,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        services=services,
        min_rating=min_rating_val,
        sort=sort,
        page=page,
    )

    template = (
        "workshops/_search_results.html"
        if request.headers.get("HX-Request")
        else "workshops/search.html"
    )
    return render_template(
        template,
        form=form,
        result=result,
        services_catalog=list_services(),
        selected_services=services,
        center_lat=lat,
        center_lng=lng,
        radius_km=radius_km,
        sort=sort,
        query=query or "",
        address=address or "",
        min_rating=min_rating or "",
    )


@bp.get("/workshops/me")
@login_required
@role_required("taller")
@approved_required
def me():
    workshop = get_workshop_for_user(current_user.id)
    return render_template("workshops/dashboard.html", workshop=workshop)


@bp.route("/workshops/me/edit", methods=["GET", "POST"])
@login_required
@role_required("taller")
@approved_required
def edit_profile():
    form = WorkshopProfileForm()
    services = list_services()
    form.services.choices = [(s.id, s.nombre) for s in services]

    workshop = get_workshop_for_user(current_user.id)
    if request.method == "GET" and workshop:
        form.nombre.data = workshop.nombre
        form.cuit.data = workshop.cuit
        form.direccion.data = workshop.direccion
        form.ciudad.data = workshop.ciudad
        form.barrio.data = workshop.barrio
        form.telefono.data = workshop.telefono
        form.email_negocio.data = workshop.email
        form.web.data = workshop.web
        form.descripcion.data = workshop.descripcion
        form.horarios.data = workshop.horario_json
        form.lat.data = workshop.lat
        form.lng.data = workshop.lng
        form.services.data = [s.id for s in workshop.services]

    if form.validate_on_submit():
        try:
            workshop = upsert_workshop_profile(
                user=current_user,
                data=form.data,
                logo=request.files.get(form.foto_logo.name),
                banner=request.files.get(form.foto_banner.name),
            )
        except ImageValidationError as e:
            flash(str(e), "error")
            return render_template(
                "workshops/profile_edit.html", form=form, workshop=workshop
            ), 400
        flash("Perfil actualizado.", "success")
        return redirect(url_for("workshops.me"))

    return render_template("workshops/profile_edit.html", form=form, workshop=workshop)


@bp.get("/workshops/me/jobs")
@login_required
@role_required("taller")
@approved_required
def my_jobs():
    return render_template("workshops/my_jobs.html")


@bp.get("/workshops/<slug>")
def detail(slug: str):
    workshop = get_workshop_by_slug(slug)
    if not workshop or not workshop.approved:
        abort(404)
    return render_template("workshops/detail.html", workshop=workshop)
