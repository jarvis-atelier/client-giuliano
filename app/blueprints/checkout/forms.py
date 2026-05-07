"""Checkout forms — single CSRF-protected form for the simulated payment.

PMV: just a CSRF token and the submit. Real gateway adds card/Yape/Niubiz
fields here.
"""
from flask_wtf import FlaskForm
from wtforms import SubmitField


class SimulatedPayForm(FlaskForm):
    submit = SubmitField("Pagar")
