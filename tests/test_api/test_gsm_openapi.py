"""Swagger must describe the same operations as the dynamic request validator."""

from fastapi.testclient import TestClient

from src.gsm.contract import CONTRACT, validator
from src.main import app


def test_published_openapi_matches_wire_contract():
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 200
        published = client.get("/openapi.json").json()
    assert "/health" in published["paths"] and "/ready" in published["paths"]
    for section, entries in CONTRACT["components"].items():
        for name, component in entries.items():
            assert published["components"][section][name] == component
    for path, methods in CONTRACT["paths"].items():
        for method, spec in methods.items():
            operation = published["paths"]["/api/v1" + path][method]
            for field in ("operationId", "parameters", "requestBody", "responses", "tags"):
                assert operation.get(field) == spec.get(field)
            assert operation["security"] == spec.get("security", CONTRACT["security"])
            if "requestBody" in spec:
                media = operation["requestBody"]["content"]["application/json"]
                request_validator = validator(media["schema"])
                assert "example" in media or media.get("examples")
                if "example" in media:
                    request_validator.validate(media["example"])
                for sample in media.get("examples", {}).values():
                    if "$ref" in sample:
                        sample = published["components"]["examples"][sample["$ref"].split("/")[-1]]
                    request_validator.validate(sample["value"])
            for response in operation["responses"].values():
                media = response.get("content", {}).get("application/json", {})
                for sample in media.get("examples", {}).values():
                    key = sample["$ref"].split("/")[-1]
                    validator(media["schema"]).validate(published["components"]["examples"][key]["value"])
