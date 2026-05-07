import re
from datetime import date

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileSize
from wtforms import (
    BooleanField,
    DateField,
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
    Optional,
    Regexp,
    ValidationError,
)

from app.models.enums import Combustible, Transmision

# AR (new): AB123CD; AR (old): ABC123. Foreign-plate bypass available via checkbox.
PATENTE_RE = re.compile(r"^[A-Z]{2}\d{3}[A-Z]{2}$|^[A-Z]{3}\d{3}$")


class VehicleForm(FlaskForm):
    marca = StringField(
        "Marca",
        validators=[DataRequired(message="Ingresá la marca."), Length(max=80)],
    )
    modelo = StringField(
        "Modelo",
        validators=[DataRequired(message="Ingresá el modelo."), Length(max=80)],
    )
    anio = IntegerField(
        "Año",
        validators=[
            DataRequired(message="Ingresá el año."),
            NumberRange(min=1950, max=date.today().year + 1, message="Año fuera de rango."),
        ],
    )
    kilometraje = IntegerField(
        "Kilometraje",
        validators=[Optional(), NumberRange(min=0, max=2_000_000, message="Kilometraje inválido.")],
    )
    patente = StringField(
        "Patente",
        validators=[Optional(), Length(max=16)],
        filters=[lambda v: (v or "").strip().upper() or None],
    )
    patente_extranjera = BooleanField("No es patente AR", default=False)
    color = StringField("Color", validators=[Optional(), Length(max=40)])
    combustible = SelectField(
        "Combustible",
        choices=[("", "—")] + [(c.value, c.value.capitalize()) for c in Combustible],
        validators=[Optional()],
    )
    transmision = SelectField(
        "Transmisión",
        choices=[("", "—"), ("manual", "Manual"), ("automatica", "Automática")],
        validators=[Optional()],
    )
    proxima_revision = DateField(
        "Próxima revisión",
        format="%Y-%m-%d",
        validators=[Optional()],
    )
    ultimo_aceite_km = IntegerField(
        "Último cambio de aceite (km)",
        validators=[Optional(), NumberRange(min=0, max=2_000_000)],
    )
    presion_psi = DecimalField(
        "Presión ruedas (psi)",
        places=1,
        validators=[Optional(), NumberRange(min=10, max=100, message="Entre 10 y 100 psi.")],
    )
    notas = TextAreaField("Notas", validators=[Optional(), Length(max=2000)])
    foto = FileField(
        "Foto del vehículo",
        validators=[
            Optional(),
            FileAllowed(["jpg", "jpeg", "png", "webp"], "Formato no permitido (JPG/PNG/WEBP)."),
            FileSize(max_size=5 * 1024 * 1024, message="La imagen supera los 5 MB."),
        ],
    )
    submit = SubmitField("Guardar")

    def validate_patente(self, field):
        value = (field.data or "").strip()
        if not value:
            return
        if self.patente_extranjera.data:
            return
        if not PATENTE_RE.match(value):
            raise ValidationError("Patente inválida (AR: AB123CD o ABC123).")


class VehicleDeleteForm(FlaskForm):
    """CSRF-only form for the delete confirmation."""

    confirm = HiddenField()
    submit = SubmitField("Eliminar")
