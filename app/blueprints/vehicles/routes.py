from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.vehicles import bp
from app.blueprints.vehicles.forms import VehicleDeleteForm, VehicleForm
from app.blueprints.vehicles.services import (
    create_vehicle,
    delete_vehicle,
    get_owned_vehicle_or_404,
    list_user_vehicles,
    update_vehicle,
)
from app.utils.decorators import role_required
from app.utils.images import ImageValidationError


@bp.get("/")
@login_required
@role_required("usuario")
def index():
    vehicles = list_user_vehicles(current_user.id)
    return render_template("vehicles/list.html", vehicles=vehicles)


@bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("usuario")
def new():
    form = VehicleForm()
    if form.validate_on_submit():
        try:
            vehicle = create_vehicle(
                owner_id=current_user.id,
                data=form.data,
                photo=request.files.get(form.foto.name),
            )
        except ImageValidationError as e:
            flash(str(e), "error")
            return render_template("vehicles/form.html", form=form, mode="new"), 400
        flash("Vehículo agregado.", "success")
        return redirect(url_for("vehicles.detail", vehicle_id=vehicle.id))
    return render_template("vehicles/form.html", form=form, mode="new")


@bp.get("/<int:vehicle_id>")
@login_required
@role_required("usuario")
def detail(vehicle_id: int):
    vehicle = get_owned_vehicle_or_404(current_user.id, vehicle_id)
    delete_form = VehicleDeleteForm()
    return render_template("vehicles/detail.html", vehicle=vehicle, delete_form=delete_form)


@bp.route("/<int:vehicle_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("usuario")
def edit(vehicle_id: int):
    vehicle = get_owned_vehicle_or_404(current_user.id, vehicle_id)
    form = VehicleForm(obj=vehicle)
    if form.validate_on_submit():
        try:
            update_vehicle(
                vehicle,
                data=form.data,
                photo=request.files.get(form.foto.name),
            )
        except ImageValidationError as e:
            flash(str(e), "error")
            return render_template("vehicles/form.html", form=form, mode="edit", vehicle=vehicle), 400
        flash("Cambios guardados.", "success")
        return redirect(url_for("vehicles.detail", vehicle_id=vehicle.id))
    return render_template("vehicles/form.html", form=form, mode="edit", vehicle=vehicle)


@bp.post("/<int:vehicle_id>/delete")
@login_required
@role_required("usuario")
def delete(vehicle_id: int):
    vehicle = get_owned_vehicle_or_404(current_user.id, vehicle_id)
    form = VehicleDeleteForm()
    if not form.validate_on_submit():
        flash("La acción expiró. Volvé a intentarlo.", "error")
        return redirect(url_for("vehicles.detail", vehicle_id=vehicle.id))
    delete_vehicle(vehicle)
    flash("Vehículo eliminado.", "info")
    return redirect(url_for("vehicles.index"))
