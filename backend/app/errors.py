"""Errors raised by the app's logic. main.py turns them into HTTP responses."""


class NotFound(Exception):
    """Something the request refers to doesn't exist (404)."""


class Conflict(Exception):
    """The action doesn't make sense in the current state (409)."""


class Invalid(Exception):
    """The input is well-formed but not acceptable (422)."""
