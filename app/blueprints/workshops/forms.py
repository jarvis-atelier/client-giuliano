import re

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileSize
from wtforms import (
    DecimalField,
    HiddenField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?$")


class WorkshopProfileForm(FlaskForm):
    nombre = StringField(
        "Nombre del taller",
        validators=[DataRequired(), Length(min=2, max=160)],
    )
    cuit = StringField(
        "CUIT",
        validators=[Optional(), Length(max=20)],
    )
    direccion = StringField(
        "Dirección",
        validators=[DataRequired(message="Necesitamos una dirección para ubicarte."), Length(max=255)],
    )
    ciudad = StringField(
        "Ciudad",
        validators=[DataRequired(), Length(max=120)],
    )
    barrio = StringField(
        "Barrio",
        validators=[Optional(), Length(max=120)],
    )
    telefono = StringField(
        "Teléfono",
        validators=[Optional(), Length(max=40)],
    )
    email_negocio = StringField(
        "Email del negocio",
        validators=[Optional(), Email(message="Email inválido."), Length(max=254)],
    )
    web = StringField(
        "Sitio web",
        validators=[Optional(), Length(max=255)],
    )
    descripcion = TextAreaField(
        "Descripción",
        validators=[Optional(), Length(max=2000)],
    )
    horarios = StringField(
        "Horarios (texto libre)",
        validators=[Optional(), Length(max=255)],
        render_kw={"placeholder": "Lun-Vie 9-18, Sáb 9-13"},
    )
    services = SelectMultipleField(
        "Servicios ofrecidos",
        coerce=int,
        choices=[],
    )
    lat = DecimalField(
        "Latitud",
        validators=[Optional(), NumberRange(min=-90, max=90)],
    )
    lng = DecimalField(
        "Longitud",
        validators=[Optional(), NumberRange(min=-180, max=180)],
    )
    foto_logo = FileField(
        "Logo",
        validators=[
            Optional(),
            FileAllowed(["jpg", "jpeg", "png", "webp"], "JPG / PNG / WEBP únicamente."),
            FileSize(max_size=5 * 1024 * 1024, message="Máx. 5 MB."),
        ],
    )
    foto_banner = FileField(
        "Foto de portada",
        validators=[
            Optional(),
            FileAllowed(["jpg", "jpeg", "png", "webp"], "JPG / PNG / WEBP únicamente."),
            FileSize(max_size=5 * 1024 * 1024, message="Máx. 5 MB."),
        ],
    )
    submit = SubmitField("Guardar perfil")


class WorkshopSearchForm(FlaskForm):
    """GET-only filter bar; CSRF intentionally disabled."""

    class Meta:
        csrf = False

    q = StringField("Búsqueda", validators=[Optional(), Length(max=120)])
    address = StringField("Dirección", validators=[Optional(), Length(max=255)])
    lat = HiddenField()
    lng = HiddenField()
    radius = HiddenField(default="10")
    sort = HiddenField(default="distance_asc")
    min_rating = HiddenField()
    services = HiddenField()  # comma-separated codes
