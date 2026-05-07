"""Admin forms — moderation, search, edit canonical parts.

These forms power the Lote 8 admin panel. Search forms are GET-based and use
``Optional()`` for every field (the same form handles ``?role=&active=``).
"""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DecimalField,
    HiddenField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Length,
    NumberRange,
    Optional as OptionalValidator,
)


class RejectBusinessForm(FlaskForm):
    """Reject a pending taller/tienda — reason required (≥10 chars)."""

    reason = TextAreaField(
        "Motivo del rechazo",
        validators=[
            DataRequired(message="Indicá el motivo."),
            Length(min=10, max=500, message="El motivo debe tener entre 10 y 500 caracteres."),
        ],
    )
    submit = SubmitField("Rechazar")


class UserSearchForm(FlaskForm):
    class Meta:
        csrf = False

    role = SelectField(
        "Rol",
        choices=[
            ("", "Todos"),
            ("usuario", "Usuario"),
            ("taller", "Taller"),
            ("tienda", "Tienda"),
            ("admin", "Admin"),
        ],
        validators=[OptionalValidator()],
        default="",
    )
    status = SelectField(
        "Estado",
        choices=[
            ("", "Todos"),
            ("active", "Activos"),
            ("pending", "Pendientes"),
            ("pending_verification", "Sin verificar"),
            ("suspended", "Suspendidos"),
            ("rejected", "Rechazados"),
        ],
        validators=[OptionalValidator()],
        default="",
    )
    q = StringField("Buscar por email", validators=[OptionalValidator(), Length(max=200)])


class BusinessSearchForm(FlaskForm):
    class Meta:
        csrf = False

    type = SelectField(
        "Tipo",
        choices=[
            ("", "Todos"),
            ("taller", "Taller"),
            ("tienda", "Tienda"),
        ],
        validators=[OptionalValidator()],
        default="",
    )
    approval_status = SelectField(
        "Aprobación",
        choices=[
            ("", "Todos"),
            ("pending", "Pendientes"),
            ("approved", "Aprobados"),
            ("rejected", "Rechazados"),
        ],
        validators=[OptionalValidator()],
        default="",
    )
    q = StringField("Buscar por email", validators=[OptionalValidator(), Length(max=200)])


class TransactionFilterForm(FlaskForm):
    class Meta:
        csrf = False

    status = SelectField(
        "Estado",
        choices=[
            ("", "Todos"),
            ("approved", "Aprobadas"),
            ("rejected", "Rechazadas"),
        ],
        validators=[OptionalValidator()],
        default="",
    )
    from_date = StringField("Desde (YYYY-MM-DD)", validators=[OptionalValidator(), Length(max=10)])
    to_date = StringField("Hasta (YYYY-MM-DD)", validators=[OptionalValidator(), Length(max=10)])


class EditPartForm(FlaskForm):
    """Admin edits a canonical Part listing — moderation."""

    nombre = StringField(
        "Nombre",
        validators=[DataRequired(), Length(min=2, max=200)],
    )
    marca = StringField("Marca", validators=[OptionalValidator(), Length(max=120)])
    modelo_compatible = StringField(
        "Modelo compatible", validators=[OptionalValidator(), Length(max=255)]
    )
    sku = StringField("SKU", validators=[OptionalValidator(), Length(max=64)])
    precio = DecimalField(
        "Precio (PEN)",
        validators=[
            DataRequired(message="Precio requerido."),
            NumberRange(min=0.01, max=99_999_999.99, message="Precio fuera de rango."),
        ],
        places=2,
    )
    stock = IntegerField(
        "Stock",
        validators=[
            DataRequired(message="Stock requerido."),
            NumberRange(min=0, max=1_000_000, message="Stock fuera de rango."),
        ],
    )
    active = BooleanField("Visible en el catálogo público", default=True)
    descripcion = TextAreaField(
        "Descripción", validators=[OptionalValidator(), Length(max=2000)]
    )
    submit = SubmitField("Guardar cambios")


class TogglePartForm(FlaskForm):
    """Hidden form for the per-row 'mostrar/ocultar' toggle on parts list."""

    part_id = HiddenField(validators=[DataRequired()])
    submit = SubmitField("Alternar")


class UserActionForm(FlaskForm):
    """Hidden CSRF form for suspend/activate actions on the users list."""

    submit = SubmitField()


class RoleChangeForm(FlaskForm):
    new_role = SelectField(
        "Nuevo rol",
        choices=[
            ("usuario", "Usuario"),
            ("taller", "Taller"),
            ("tienda", "Tienda"),
            ("admin", "Admin"),
        ],
        validators=[DataRequired()],
    )
    submit = SubmitField("Cambiar rol")
