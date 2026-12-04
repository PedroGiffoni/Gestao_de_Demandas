from .conftest import REPORT_CARD_FIELDS
P = "/api/v1"


def test_only_admin_can_create_boards_and_manage_members(clients):
    denied = clients["manager"].post(P + "/boards", json={"name": "Interno", "user_ids": [2]})
    assert denied.status_code == 403

    created = clients["admin"].post(
        P + "/boards",
        json={"name": "Demandas internas", "description": "Trabalho do setor", "user_ids": [2]},
    )
    assert created.status_code == 201, created.text
    board_id = created.json()["id"]
    assert created.json()["members"][0]["username"] == "manager"
    columns = clients["admin"].get(P + "/board/columns", headers={"X-Board-ID": str(board_id)})
    assert columns.status_code == 200
    blocked = [column for column in columns.json() if column["title"] == "Bloqueio"]
    assert len(blocked) == 1
    assert blocked[0]["is_system"] is False

    # Admin membership edits must work even while the selected context is another board.
    updated = clients["admin"].put(
        f"{P}/boards/{board_id}",
        json={"name": "Demandas internas", "description": "Trabalho do setor", "user_ids": [2, 4]},
    )
    assert updated.status_code == 200, updated.text
    assert {member["id"] for member in updated.json()["members"]} == {2, 4}

    visible = clients["manager"].get(P + "/boards").json()
    assert board_id in {board["id"] for board in visible}
    denied_update = clients["manager"].put(
        f"{P}/boards/{board_id}",
        json={"name": "Alterado", "description": "", "user_ids": [2]},
    )
    assert denied_update.status_code == 403


def test_board_isolation_and_supplier_assignment_scope(clients):
    board = clients["admin"].post(
        P + "/boards",
        json={"name": "Demandas terceirizadas", "user_ids": [2, 4]},
    )
    assert board.status_code == 201, board.text
    board_id = board.json()["id"]

    manager = clients["manager"]
    manager.headers["X-Board-ID"] = str(board_id)
    own = manager.post(P + "/tasks", json={**REPORT_CARD_FIELDS, "title": "Atividade do novo quadro", "supplier_id": 1})
    other_supplier = manager.post(P + "/tasks", json={**REPORT_CARD_FIELDS, "title": "Outra atividade", "supplier_id": 2})
    assert own.status_code == 201, own.text
    assert other_supplier.status_code == 201, other_supplier.text

    admin = clients["admin"]
    admin.headers["X-Board-ID"] = "1"
    assert admin.get(f"{P}/tasks/{own.json()['id']}").status_code == 404
    assert admin.get(P + "/dashboard").json()["planned"] == 0
    assert admin.get(P + "/reports/preview").json()["items"] == []
    admin.headers["X-Board-ID"] = str(board_id)
    assert admin.get(f"{P}/tasks/{own.json()['id']}").status_code == 200
    assert admin.get(P + "/dashboard").json()["planned"] == 2
    report = admin.get(P + "/reports/preview").json()
    assert {item["id"] for item in report["items"]} == {own.json()["id"], other_supplier.json()["id"]}
    columns = admin.get(P + "/board/columns").json()
    assert {column["key"] for column in columns} >= {"backlog", "todo", "production", "review", "done"}

    unassigned_user = clients["no_grant"]
    unassigned_user.headers["X-Board-ID"] = str(board_id)
    assert unassigned_user.get(P + "/tasks").status_code == 403

    supplier = clients["supplier"]
    supplier.headers["X-Board-ID"] = str(board_id)
    visible = supplier.get(P + "/tasks").json()
    assert [task["title"] for task in visible] == ["Atividade do novo quadro"]
    assert supplier.get(f"{P}/tasks/{other_supplier.json()['id']}").status_code == 404


def test_rename_default_review_column(clients):
    admin = clients["admin"]
    renamed = admin.put(f"{P}/board/columns/review", json={"title": "Validação do cliente"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["key"] == "review"
    columns = admin.get(P + "/board/columns").json()
    assert next(column for column in columns if column["key"] == "review")["title"] == "Validação do cliente"


def test_admin_can_remove_a_board_from_active_use(clients):
    admin = clients["admin"]
    created = admin.post(P + "/boards", json={"name": "Quadro temporário", "user_ids": [2]})
    assert created.status_code == 201, created.text
    identity = created.json()["id"]
    path = f"{P}/boards/{identity}"
    assert clients["supplier"].delete(path).status_code == 403
    assert admin.delete(P + "/boards/1").status_code == 409
    assert admin.delete(path, headers={"X-Board-ID": str(identity)}).status_code == 200
    assert identity not in {board["id"] for board in admin.get(P + "/boards").json()}
    assert admin.get(P + "/board/columns", headers={"X-Board-ID": str(identity)}).status_code == 403
    assert admin.delete(path).status_code == 404


def test_professional_catalogue_and_inactive_supplier_access(clients):
    admin = clients["admin"]
    supplier = clients["supplier"]
    path = P + "/professionals"
    profile = {
        "name": "Pessoa de exemplo", "email": "pessoa@example.test",
        "function": "Engenharia de Dados", "seniority": "Pleno", "active": True, "rate_cents": 12550,
    }
    assert supplier.get(path).status_code == 403
    created = admin.post(path, json=profile)
    assert created.status_code == 201, created.text
    assert created.json()["seniority"] == "Pleno"
    assert created.json()["user_id"] is None
    assert created.json()["rate_cents"] == 12550
    identity = created.json()["id"]
    for _ in range(2):
        updated = admin.put(f"{path}/{identity}", json={**profile, "rate_cents": 13200})
        assert updated.status_code == 200
        assert updated.json()["rate_cents"] == 13200
    assert [rate["cents"] for rate in admin.get(f"{P}/suppliers/{identity}/rates").json()] == [13200, 12550]
    assert next(row for row in admin.get(path).json() if row["id"] == identity)["rate_cents"] == 13200
    assert supplier.get(P + "/auth/me").status_code == 200
    assert admin.patch(path + "/1/status", json={"active": False}).status_code == 200
    assert supplier.get(P + "/auth/me").status_code == 403
    assert admin.post(P + "/boards", json={"name": "Restrito", "user_ids": [4]}).status_code == 422
    assert admin.put(path + "/1", json=profile).status_code == 200
    assert supplier.get(P + "/auth/me").status_code == 200


def test_manager_can_delete_only_items_in_authorized_boards(clients):
    admin, manager = clients["admin"], clients["no_grant"]
    private = admin.post(P + "/boards", json={"name": "Privado do Admin"})
    assert private.status_code == 201
    assert manager.delete(f"{P}/boards/{private.json()['id']}").status_code == 404

    created = admin.post(P + "/boards", json={"name": "Quadro do Gestor", "user_ids": [3, 4]})
    assert created.status_code == 201
    board_id = created.json()["id"]
    scoped = {"X-Board-ID": str(board_id)}
    task = admin.post(P + "/tasks", headers=scoped, json={**REPORT_CARD_FIELDS, "title": "Remover atividade"})
    sprint = admin.post(P + "/sprints", headers=scoped, json={
        "name": "Remover sprint", "objective": "Teste de exclusão",
        "starts": "2026-01-01", "ends": "2026-01-07",
    })
    assert task.status_code == sprint.status_code == 201
    sprint_id = sprint.json()["id"]
    sprint_row = next(row for row in manager.get(P + "/sprints", headers=scoped).json() if row["id"] == sprint_id)
    sprint_path = f"{P}/sprints/{sprint_id}?expected_version={sprint_row['version']}"
    assert manager.delete(sprint_path, headers={"X-Board-ID": "1"}).status_code == 404
    assert clients["supplier"].delete(sprint_path, headers=scoped).status_code == 403
    assert manager.delete(sprint_path, headers=scoped).status_code == 200
    item = task.json()
    task_path = f"{P}/tasks/{item['id']}?expected_version={item['version']}"
    assert clients["supplier"].delete(task_path, headers=scoped).status_code == 403
    assert manager.delete(task_path, headers=scoped).status_code == 403
    assert admin.delete(task_path, headers={"X-Board-ID": "1"}).status_code == 404
    assert admin.delete(task_path, headers=scoped).status_code == 200
    assert manager.get(P + "/tasks", headers=scoped).json() == []
    assert manager.get(P + "/sprints", headers=scoped).json() == []
    assert manager.delete(f"{P}/boards/{board_id}", headers=scoped).status_code == 200
    assert manager.get(P + "/tasks", headers=scoped).status_code == 403


def test_activity_numbers_are_independent_and_never_reused_after_archive(clients):
    admin = clients["admin"]
    board = admin.post(P + "/boards", json={"name": "Segundo quadro numerado"})
    assert board.status_code == 201, board.text
    other = str(board.json()["id"])

    def add(board_id):
        response = admin.post(
            P + "/tasks", headers={"X-Board-ID": board_id},
            json={**REPORT_CARD_FIELDS, "title": "Atividade numerada"},
        )
        assert response.status_code == 201, response.text
        return response.json()

    first = add("1")
    assert first["activity_number"] == 1
    assert add(other)["activity_number"] == 1
    response = admin.delete(
        f"{P}/tasks/{first['id']}?expected_version={first['version']}",
        headers={"X-Board-ID": "1"},
    )
    assert response.status_code == 200, response.text
    second = add("1")
    assert second["activity_number"] == add(other)["activity_number"] == 2
    filtered = admin.get(P + "/tasks", headers={"X-Board-ID": "1"}, params={"jql": "activity_number = 2"})
    assert filtered.status_code == 200, filtered.text
    assert [row["id"] for row in filtered.json()] == [second["id"]]


def test_sprint_creation_and_active_archive_follow_admin_manager_roles(clients):
    admin, manager = clients["admin"], clients["no_grant"]
    data = {
        "name": "Sprint ativa para arquivar", "objective": "Teste de acesso",
        "starts": "2026-01-01", "ends": "2026-01-07",
    }
    assert clients["supplier"].post(P + "/sprints", json=data).status_code == 403
    account = {"username": "equipe-interna", "password": "Senha123", "role": "internal", "board_id": 1}
    assert admin.post(P + "/users", json={**account, "grants": ["manage_sprints"]}).status_code == 201
    internal = clients["other"]
    login = internal.post(P + "/auth/login", json={"username": account["username"], "password": account["password"]})
    assert login.status_code == 200, login.text
    internal.headers["X-CSRF-Token"] = login.json()["csrf"]
    assert internal.post(P + "/sprints", json=data).status_code == 403

    created = manager.post(P + "/sprints", json=data)
    assert created.status_code == 201, created.text
    sprint_id = created.json()["id"]
    sprint_path = f"{P}/sprints/{sprint_id}"

    def sprint():
        return next(row for row in admin.get(P + "/sprints").json() if row["id"] == sprint_id)

    card = admin.post(P + "/tasks", json={**REPORT_CARD_FIELDS, "title": "Card preservado"}).json()
    added = admin.post(sprint_path + "/tasks", json={
        "task_id": card["id"], "task_version": card["version"], "version": sprint()["version"],
    })
    assert added.status_code == 200, added.text
    started = admin.post(sprint_path + "/action", json={"action": "start", "version": sprint()["version"]})
    assert started.status_code == 200, started.text
    delete_path = f"{sprint_path}?expected_version={sprint()['version']}"
    assert internal.delete(delete_path).status_code == 403
    assert clients["supplier"].delete(delete_path).status_code == 403
    assert manager.delete(delete_path).status_code == 200
    assert sprint_id not in {row["id"] for row in admin.get(P + "/sprints").json()}

    preserved = admin.get(f"{P}/tasks/{card['id']}").json()
    assert preserved["id"] == card["id"]
    assert preserved["sprint_id"] is None
    assert preserved["status"] == added.json()["status"]
