"""Build monthly HTML from the current approved version of each card."""

import json
import re
from datetime import date, datetime, time, timezone
from functools import lru_cache
from pathlib import Path
from unicodedata import normalize
from zoneinfo import ZoneInfo

from sqlalchemy import and_, select

from .models import Approval, Assignment, Board, CatalogOrder, CatalogProject, Hours, Sprint, Supplier, Task
from .repositories import filter_catalog
from .services import current_schema, field_value
from .settings import APP_TIMEZONE, local_today, timestamp_date

ASSET = Path(__file__).with_name("report_assets") / "monthly_template.html"
MARKER = re.compile(r'(<script type="application/json" id="dados">)(.*?)(</script>)', re.S)


@lru_cache(maxsize=1)
def template():
    return ASSET.read_text(encoding="utf-8")


def field_label(value):
    return "".join(char for char in normalize("NFKD", value.casefold()) if char.isalnum())


def activity_fields(db, user, task):
    accepted = {"os": "os", "ordemdeservico": "os", "projeto": "projeto", "servicodocatalogo": "cat"}
    fields = {key: value for key, value in {
        "os": task.report_os, "projeto": task.report_project, "cat": task.report_service,
    }.items() if value and value.strip()}
    if len(fields) == 3:
        return fields
    schema = current_schema(db, task)
    if schema:
        for field in schema.fields:
            key = accepted.get(field_label(field["label"]))
            if key and user.role in field["visible_to"]:
                value = field_value(task, schema, field)
                if isinstance(value, (str, int)) and not isinstance(value, bool):
                    fields.setdefault(key, str(value).strip())
    return fields


def build_monthly_report(
    db, user, month, kind, financial, *, supplier_id=None, sprint_id=None,
    order_id=None, project_id=None,
):
    first = date.fromisoformat(month + "-01")
    following = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    zone = ZoneInfo(APP_TIMEZONE)
    start, end = (
        datetime.combine(day, time.min, tzinfo=zone).astimezone(timezone.utc).isoformat()
        for day in (first, following)
    )
    html = template()
    marker = MARKER.search(html)
    model = json.loads(marker.group(2))
    board = db.get(Board, user.active_board_id)
    model.update(kind=kind, financial=financial, board=board.name, incompleteCards=0)
    model["meta"].update(mes=month, emissao=local_today().isoformat())
    orders = {item["cod"].casefold(): item for item in model["oss"]}
    orders.update({
        row.code.casefold(): {"cod": row.code, "nome": row.name}
        for row in db.scalars(select(CatalogOrder))
    })
    model.update(oss=[], projetos=[], profs=[], ativs=[])
    people, used_orders, used_projects = {}, {}, {}
    query = (
        select(Task).where(Task.board_id == user.active_board_id)
        .add_columns(Approval, Assignment, Supplier, Sprint.name, Hours.comment, CatalogProject.name, CatalogOrder.code)
        .join(Approval, and_(Approval.task_id == Task.id, Approval.hours_version == Task.hours_version))
        .join(Assignment, and_(Assignment.id == Approval.assignment_id, Assignment.task_id == Task.id))
        .join(Supplier, Supplier.id == Assignment.supplier_id)
        .outerjoin(Sprint, Sprint.id == Approval.sprint_id)
        .outerjoin(Hours, and_(Hours.task_id == Task.id, Hours.version == Approval.hours_version))
        .outerjoin(CatalogProject, CatalogProject.id == Task.project_id)
        .outerjoin(CatalogOrder, CatalogOrder.id == CatalogProject.order_id)
        .where(
            Task.status == "done", Task.approval == "approved", Approval.approved.is_(True), Approval.used_minutes > 0,
            Approval.created_at >= start, Approval.created_at < end,
        )
        .order_by(Approval.created_at, Task.id)
    )
    query = filter_catalog(query, order_id, project_id)
    if supplier_id is not None:
        query = query.where(Assignment.supplier_id == supplier_id)
    if sprint_id is not None:
        query = query.where(Approval.sprint_id == sprint_id)
    for task, approval, assignment, person, sprint, worklog, project_name, order_code in db.execute(query):
        fields = activity_fields(db, user, task)
        if order_code is not None:
            fields.update(os=order_code, projeto=project_name)
        if not task.description.strip() or not all(fields.get(key) for key in ("os", "projeto", "cat")):
            model["incompleteCards"] += 1
            continue
        person_key = f"p-{person.id}"
        people.setdefault(person_key, {
            "id": person_key, "nome": person.name,
            "perfil": " – ".join(value for value in (person.function, person.seniority) if value),
        })
        order = fields.get("os", "")
        if order:
            match = orders.get(order.casefold(), {"cod": order, "nome": ""})
            order = match["cod"]
            used_orders.setdefault(order, match)
        project = fields["projeto"]
        used_projects.setdefault((order, project), {"nome": project, "os": order})
        if order and order not in people[person_key].setdefault("oss", []):
            people[person_key]["oss"].append(order)
        activity = {
            "id": f"card-{task.id}", "data": timestamp_date(approval.created_at),
            "prof": person_key, "sprint": sprint or "", "os": order,
            "projeto": fields.get("projeto", ""), "cat": fields.get("cat", ""),
            "desc": "\n".join(filter(None, (f"Atividade {task.activity_number} · {task.title}", task.description, worklog))),
            "horas": approval.used_minutes / 60,
            "minutes": approval.used_minutes,
        }
        if financial:
            activity["rateCents"] = assignment.rate_cents
            # Round each approved assignment to cents, as in the financial exports.
            activity["costCents"] = (approval.used_minutes * assignment.rate_cents + 30) // 60
        model["ativs"].append(activity)
    model["profs"] = list(people.values())
    model["oss"] = list(used_orders.values())
    model["projetos"] = list(used_projects.values())
    payload = json.dumps(model, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return html[:marker.start(2)] + payload + html[marker.end(2):]
