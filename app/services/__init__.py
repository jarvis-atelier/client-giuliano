"""Application service layer (cross-cutting helpers used by blueprints).

Each module here SHOULD be importable without a Flask app context being
already pushed; functions that need ``current_app`` accept it implicitly via
Flask's app context proxy when called inside a request / CLI invocation.
"""
