"""Parts blueprint forms — catalog form, listing form, search filters.

PMV note: ``Part`` conflates the master catalog and the per-tienda listing in
one row. The two forms below split the user-facing concerns:

- ``PartForm`` (admin): canonical fields that describe what the repuesto IS —
  name, brand, modelo_compatible, year-range, codigo_oem, descripcion, foto.
- ``PartListingForm`` (tienda dashboard): commercial fields — precio, stock,
  dias_entrega, observaciones, plus the catalog descriptors (so a tienda can
  add brand-new parts without an admin pre-populating the catalog).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField,
    DecimalField,
    HiddenField,
    IntegerField,
    StringField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Length,
    NumberRange,
    Optional as OptionalValidator,
    ValidationError,
)


class PartForm(FlaskForm):
    """Master-catalog form (admin-only canonical entries)."""

    nombre = StringField(
        "Nombre", validators=[DataRequired(), Length(min=2, max=200)]
    )
    marca = StringField("Marca compatible", validators=[OptionalValidator(), Length(max=120)])
    modelo_compatible = StringField(
        "Modelo compatible", validators=[OptionalValidator(), Length(max=255)]
    )
    anio_compat_min = IntegerField(
        "Año compatible (desde)",
        validators=[OptionalValidator(), NumberRange(min=1950, max=2100)],
    )
    anio_compat_max = IntegerField(
        "Año compatible (hasta)",
        validators=[OptionalValidator(), NumberRange(min=1950, max=2100)],
    )
    codigo_oem = StringField(
        "Código OEM", validators=[OptionalValidator(), Length(max=64)]
    )
    descripcion = TextAreaField(
        "Descripción", validators=[OptionalValidator(), Length(max=4000)]
    )
    foto = FileField(
        "Foto (JPG/PNG/WEBP, máx. 5 MB)",
        validators=[FileAllowed(["jpg", "jpeg", "png", "webp"])],
    )

    def validate_anio_compat_max(self, field):
        if field.data is not None and self.anio_compat_min.data is not None:
            if int(field.data) < int(self.anio_compat_min.data):
                raise ValidationError("El año máximo debe ser mayor o igual al mínimo.")
        if field.data is not None and field.data > date.today().year + 1:
            raise ValidationError("Año fuera de rango.")


class PartListingForm(FlaskForm):
    """Tienda-side form combining catalog descriptors + commercial fields."""

    nombre = StringField(
        "Nombre del repuesto", validators=[DataRequired(), Length(min=2, max=200)]
    )
    marca = StringField(
        "Marca compatible", validators=[OptionalValidator(), Length(max=120)]
    )
    modelo_compatible = StringField(
        "Modelo compatible", validators=[OptionalValidator(), Length(max=255)]
    )
    anio_compat_min = IntegerField(
        "Año (desde)", validators=[OptionalValidator(), NumberRange(min=1950, max=2100)]
    )
    anio_compat_max = IntegerField(
        "Año (hasta)", validators=[OptionalValidator(), NumberRange(min=1950, max=2100)]
    )
    codigo_oem = StringField(
        "Código OEM", validators=[OptionalValidator(), Length(max=64)]
    )
    sku = StringField(
        "SKU interno", validators=[OptionalValidator(), Length(max=64)]
    )

    precio = DecimalField(
        "Precio (PEN)",
        places=2,
        rounding=None,
        validators=[
            DataRequired(),
            NumberRange(min=Decimal("0.01"), max=Decimal("99999999.99")),
        ],
    )
    stock = IntegerField(
        "Stock disponible",
        validators=[DataRequired(), NumberRange(min=0, max=10_000)],
    )
    dias_entrega = IntegerField(
        "Días estimados de entrega",
        default=3,
        validators=[DataRequired(), NumberRange(min=0, max=90)],
    )
    descripcion = TextAreaField(
        "Descripción", validators=[OptionalValidator(), Length(max=4000)]
    )
    observaciones = TextAreaField(
        "Observaciones para el comprador",
        validators=[OptionalValidator(), Length(max=1000)],
    )
    active = BooleanField("Disponible para la venta", default=True)
    foto = FileField(
        "Foto (JPG/PNG/WEBP, máx. 5 MB)",
        validators=[FileAllowed(["jpg", "jpeg", "png", "webp"])],
    )

    def validate_anio_compat_max(self, field):
        if field.data is not None and self.anio_compat_min.data is not None:
            if int(field.data) < int(self.anio_compat_min.data):
                raise ValidationError("El año máximo debe ser mayor o igual al mínimo.")


class PartsSearchForm(FlaskForm):
    """Public search form — query string driven, GET-only (no CSRF)."""

    class Meta:
        csrf = False

    q = StringField("Buscar", validators=[OptionalValidator(), Length(max=200)])
    marca = StringField("Marca", validators=[OptionalValidator(), Length(max=120)])
    modelo = StringField("Modelo", validators=[OptionalValidator(), Length(max=255)])
    anio = IntegerField(
        "Año del vehículo", validators=[OptionalValidator(), NumberRange(min=1950, max=2100)]
    )


class SelectListingForm(FlaskForm):
    """Hidden CSRF form for ``POST /parts/<id>/select``."""

    listing_id = HiddenField("listing_id", validators=[DataRequired()])
    order_id = HiddenField("order_id", validators=[DataRequired()])


class RemovePartFromOrderForm(FlaskForm):
    """Hidden CSRF form for ``POST /orders/<order_id>/items/<item_id>/remove``."""

    pass


class DeleteListingForm(FlaskForm):
    """Hidden CSRF form for ``POST /dashboard/parts/listings/<id>/delete``."""

    pass
