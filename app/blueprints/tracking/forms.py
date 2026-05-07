"""Tracking forms — POST CSRF protection for state transitions."""
from flask_wtf import FlaskForm
from wtforms import IntegerField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class TransitionForm(FlaskForm):
    """Body for POST /jobs/<id>/transition.

    ``to_status`` is one of: pendiente | en_proceso | finalizado.
    ``reason`` is optional for forward transitions; required for admin reverse.
    """

    to_status = StringField("estado", validators=[DataRequired(), Length(max=20)])
    reason = TextAreaField("motivo", validators=[Optional(), Length(max=500)])


class ReviewForm(FlaskForm):
    """User review for a finalized order — N4 minimal feature.

    Owner submits a 1-5 rating + optional comment when ``service_status=finalizado``.
    On submit we persist a Review row and recompute ``Workshop.rating_avg``.
    """

    rating = IntegerField(
        "puntuación",
        validators=[DataRequired(), NumberRange(min=1, max=5)],
    )
    comentario = TextAreaField(
        "comentario",
        validators=[Optional(), Length(max=1000)],
    )
