"""FastAPI backend entry point for QuickBasket Support Copilot.

Re-exports ``app`` and ``create_app`` from ``copilot.api`` so the server can be
started via either ``uvicorn backend.main:app`` or ``uvicorn copilot.api:app``
while keeping the ``copilot/`` package at the repository root per
TECH-REQUIREMENTS.md.
"""

from copilot.api import app, create_app

__all__ = ["app", "create_app"]
