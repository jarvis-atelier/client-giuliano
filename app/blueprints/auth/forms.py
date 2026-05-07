import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, RadioField, StringField, SubmitField, TextAreaField
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    Regexp,
    ValidationError,
)


def _password_complexity(form, field):
    value = field.data or ""
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValidationError("La contraseña debe contener al menos una letra y un número.")


class RegisterForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Ingresá tu email."),
            Email(message="Email inválido."),
            Length(max=254),
        ],
        render_kw={"autocomplete": "email", "inputmode": "email", "spellcheck": "false"},
    )
    password = PasswordField(
        "Contraseña",
        validators=[
            DataRequired(message="Ingresá una contraseña."),
            Length(min=10, max=128, message="Mínimo 10 caracteres."),
            _password_complexity,
        ],
        render_kw={"autocomplete": "new-password"},
    )
    password_confirm = PasswordField(
        "Repetir contraseña",
        validators=[
            DataRequired(message="Repetí la contraseña."),
            EqualTo("password", message="Las contraseñas no coinciden."),
        ],
        render_kw={"autocomplete": "new-password"},
    )
    role_choice = RadioField(
        "Tipo de cuenta",
        choices=[
            ("usuario", "Usuario"),
            ("taller", "Taller"),
            ("tienda", "Tienda"),
        ],
        default="usuario",
        validators=[
            DataRequired(message="Elegí un tipo de cuenta."),
            Regexp(r"^(usuario|taller|tienda)$", message="Tipo de cuenta inválido."),
        ],
    )
    submit = SubmitField("Crear cuenta")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=254)],
        render_kw={"autocomplete": "email", "inputmode": "email"},
    )
    password = PasswordField(
        "Contraseña",
        validators=[DataRequired()],
        render_kw={"autocomplete": "current-password"},
    )
    remember = BooleanField("Mantenerme conectado", default=False)
    submit = SubmitField("Ingresar")


class ForgotForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=254)],
        render_kw={"autocomplete": "email", "inputmode": "email"},
    )
    submit = SubmitField("Enviar enlace")


class ResetForm(FlaskForm):
    password = PasswordField(
        "Nueva contraseña",
        validators=[
            DataRequired(),
            Length(min=10, max=128, message="Mínimo 10 caracteres."),
            _password_complexity,
        ],
        render_kw={"autocomplete": "new-password"},
    )
    password_confirm = PasswordField(
        "Repetir contraseña",
        validators=[
            DataRequired(),
            EqualTo("password", message="Las contraseñas no coinciden."),
        ],
        render_kw={"autocomplete": "new-password"},
    )
    submit = SubmitField("Cambiar contraseña")


class AdminApprovalForm(FlaskForm):
    decision = RadioField(
        "Decisión",
        choices=[("approve", "Aprobar"), ("reject", "Rechazar")],
        validators=[DataRequired(), Regexp(r"^(approve|reject)$")],
    )
    reason = TextAreaField(
        "Motivo (obligatorio si rechazás)",
        validators=[Optional(), Length(max=500)],
    )
    submit = SubmitField("Confirmar")

    def validate_reason(self, field):
        if (self.decision.data == "reject") and not (field.data and field.data.strip()):
            raise ValidationError("Indicá el motivo del rechazo.")
