"""Quotes blueprint forms — request form (multi-step), workshop selection, response form."""
from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileSize
from wtforms import (
    DecimalField,
    HiddenField,
    IntegerField,
    MultipleFileField,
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
    ValidationError,
)


URGENCIA_CHOICES = [
    ("baja", "Baja — puedo esperar"),
    ("media", "Media — esta semana"),
    ("alta", "Alta — lo antes posible"),
]


class QuoteRequestForm(FlaskForm):
    """Step 1 — vehicle + problem description."""

    vehicle_id = SelectField(
        "Vehículo",
        coerce=int,
        validators=[DataRequired(message="Elegí un vehículo.")],
    )
    descripcion = TextAreaField(
        "Describí el problema",
        validators=[
            DataRequired(message="Contanos qué le pasa."),
            Length(min=20, max=2000, message="Entre 20 y 2000 caracteres."),
        ],
    )
    urgencia = SelectField(
        "Urgencia",
        choices=URGENCIA_CHOICES,
        default="media",
        validators=[DataRequired()],
    )
    fotos = MultipleFileField(
        "Fotos (opcional, hasta 3)",
        validators=[
            Optional(),
            FileAllowed(["jpg", "jpeg", "png", "webp"], "Solo JPG, PNG o WEBP."),
            FileSize(max_size=5 * 1024 * 1024, message="Cada foto, máx. 5 MB."),
        ],
    )
    submit = SubmitField("Continuar")

    def validate_fotos(self, field):
        files = [f for f in (field.data or []) if getattr(f, "filename", "")]
        if len(files) > 3:
            raise ValidationError("Máximo 3 fotos.")


class WorkshopSelectionForm(FlaskForm):
    """Step 2 — pick up to 5 talleres from a search/list (anti-spam cap).

    Targets are submitted as a CSV in a hidden field, populated by the JS
    chip toggles in the template (consistent with the workshops search filters).
    """

    targets_csv = HiddenField(validators=[DataRequired(message="Elegí al menos un taller.")])
    submit = SubmitField("Enviar solicitud")

    def parsed_target_ids(self) -> list[int]:
        raw = (self.targets_csv.data or "").strip()
        if not raw:
            return []
        out: list[int] = []
        seen: set[int] = set()
        for chunk in raw.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            try:
                wid = int(chunk)
            except (TypeError, ValueError):
                continue
            if wid in seen:
                continue
            seen.add(wid)
            out.append(wid)
        return out

    def validate_targets_csv(self, field):
        ids = self.parsed_target_ids()
        if not ids:
            raise ValidationError("Elegí al menos un taller.")
        if len(ids) > 5:
            raise ValidationError("Máximo 5 talleres por solicitud.")


class QuoteResponseForm(FlaskForm):
    """Taller's quote — required fields per spec RF-Q-04."""

    precio_estimado = DecimalField(
        "Precio estimado (PEN)",
        places=2,
        validators=[
            DataRequired(message="Indicá el precio."),
            NumberRange(min=0.01, max=99_999_999.99, message="Precio fuera de rango."),
        ],
    )
    descripcion_trabajo = TextAreaField(
        "Descripción del trabajo",
        validators=[
            DataRequired(message="Describí el trabajo."),
            Length(min=20, max=2000, message="Entre 20 y 2000 caracteres."),
        ],
    )
    tiempo_estimado_dias = IntegerField(
        "Tiempo estimado (días)",
        validators=[
            DataRequired(message="Indicá el tiempo."),
            NumberRange(min=1, max=90, message="Entre 1 y 90 días."),
        ],
    )
    repuestos_sugeridos = TextAreaField(
        "Repuestos sugeridos (uno por línea — opcional)",
        validators=[Optional(), Length(max=2000)],
        description="Formato libre: nombre, cantidad, precio aprox. (ej: pastillas freno, 1, 12000)",
    )
    submit = SubmitField("Enviar cotización")

    def parsed_repuestos(self) -> list[dict]:
        """Parse the textarea into a list of {nombre, cantidad, precio_aprox}.

        Each non-empty line: ``nombre[, cantidad[, precio_aprox]]``. Quantity defaults
        to 1, price to None. Lines with no name are skipped.
        """
        raw = (self.repuestos_sugeridos.data or "").strip()
        if not raw:
            return []
        items: list[dict] = []
        for line in raw.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if not parts or not parts[0]:
                continue
            nombre = parts[0][:120]
            cantidad = 1
            precio = None
            if len(parts) > 1 and parts[1]:
                try:
                    cantidad = max(1, int(parts[1]))
                except (TypeError, ValueError):
                    cantidad = 1
            if len(parts) > 2 and parts[2]:
                try:
                    precio = float(parts[2].replace(".", "").replace(",", "."))
                except (TypeError, ValueError):
                    precio = None
            items.append({"nombre": nombre, "cantidad": cantidad, "precio_aprox": precio})
        return items


class AcceptQuoteForm(FlaskForm):
    """CSRF-protected form for the acceptance action."""

    quote_id = HiddenField(validators=[DataRequired()])
    submit = SubmitField("Aceptar cotización")
