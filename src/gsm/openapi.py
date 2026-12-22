"""Publish the wire contract used by the dynamic GSM request handlers in FastAPI."""

from copy import deepcopy

from fastapi import FastAPI

from src.gsm.contract import CONTRACT


def install_openapi(app: FastAPI, prefix: str) -> None:
    """Keep native FastAPI routes and document GSM paths on the same origin."""
    generate = app.openapi

    def openapi() -> dict:
        if app.openapi_schema is not None:
            return app.openapi_schema
        schema = generate()
        schema["info"]["version"] = CONTRACT["info"]["version"]
        for section, entries in CONTRACT["components"].items():
            schema.setdefault("components", {}).setdefault(section, {}).update(deepcopy(entries))
        for path, methods in CONTRACT["paths"].items():
            for method, canonical in methods.items():
                operation = deepcopy(canonical)
                operation.setdefault("security", CONTRACT["security"])
                roles = ", ".join(operation["x-roles"])
                operation["description"] = f"**Quyền:** {roles}\n\n{operation['description']}"
                schema["paths"][prefix + path][method] = operation
        return schema

    app.openapi = openapi
