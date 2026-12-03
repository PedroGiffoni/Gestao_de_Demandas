from .conftest import REPORT_CARD_FIELDS


def test_catalog_crud_and_card_must_reference_one_registered_pair(clients):
    admin = clients["admin"]
    catalog = "/api/v1/catalog"
    cards = "/api/v1/tasks"
    order_data = {"code": "OS 99", "name": "Catálogo de teste"}
    created_order = admin.post(f"{catalog}/orders", json=order_data)
    assert created_order.status_code == 201, created_order.text
    order = created_order.json()
    order_url = f"{catalog}/orders/{order['id']}"
    assert admin.put(order_url, json={**order_data, "name": "Nome atualizado"}).status_code == 200

    project_data = {"name": "Produto de dados", "order_id": order["id"]}
    created_project = admin.post(f"{catalog}/projects", json=project_data)
    assert created_project.status_code == 201, created_project.text
    project = created_project.json()
    project_url = f"{catalog}/projects/{project['id']}"
    assert admin.put(project_url, json={**project_data, "name": "Produto atualizado"}).status_code == 200
    assert admin.delete(order_url).status_code == 409

    data = {
        **REPORT_CARD_FIELDS,
        "title": "Card com projeto validado",
        "report_project": "Produto atualizado",
        "project_id": project["id"],
    }
    assert admin.post(cards, json=data).status_code == 422
    data["report_os"] = order["code"]
    assert admin.post(cards, json={**data, "report_service": "Fora do catálogo"}).status_code == 422
    result = admin.post(cards, json=data)
    assert result.status_code == 201, result.text
    card = result.json()
    assert card["project_id"] == project["id"]
    assert admin.delete(project_url).status_code == 409

    card_url = f"{cards}/{card['id']}"
    assert admin.put(card_url, json={**data, "version": card["version"], "report_os": "OS 01"}).status_code == 422
    assert admin.put(card_url, json={**data, "version": card["version"], "report_service": "Fora do catálogo"}).status_code == 422
    updated = admin.put(card_url, json={**REPORT_CARD_FIELDS, "title": "Card movido", "version": card["version"]})
    assert updated.status_code == 200, updated.text
    assert updated.json()["project_id"] != project["id"]
    assert admin.delete(project_url).status_code == 200
    assert admin.delete(order_url).status_code == 200


def test_catalog_filters_apply_to_backlog_and_operational_summary(clients):
    admin = clients["admin"]
    base = "/api/v1"
    catalogue = admin.get(f"{base}/catalog").json()
    assert len(catalogue["services"]) == 70
    assert REPORT_CARD_FIELDS["report_service"] in catalogue["services"]
    order = catalogue["orders"][0]
    project = catalogue["projects"][0]
    created = admin.post(f"{base}/tasks", json={**REPORT_CARD_FIELDS, "title": "Catálogo filtrado"})
    assert created.status_code == 201, created.text
    identity = created.json()["id"]
    filters = {"order_id": order["id"], "project_id": project["id"], "supplier_id": 1}
    rows = admin.get(f"{base}/tasks", params=filters).json()
    assert {row["id"] for row in rows} == {identity}
    analysis = admin.get(f"{base}/reports/analysis", params=filters)
    assert analysis.status_code == 200, analysis.text
    assert analysis.json()["summary"]["catalog_breakdown"]["projects"] == [
        {"name": "OS 01 · Projeto de teste", "cards": 1, "used_minutes": 0}
    ]
    assert admin.get(f"{base}/tasks", params={**filters, "order_id": 999}).json() == []
