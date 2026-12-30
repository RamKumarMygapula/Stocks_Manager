
import json

from app.config import IPO_FILE, APPLIED_IPO_FILE
from app.ipo.schemas import IPOListResponse
from app.ipo.service import refresh_upcoming_ipos
from uuid import uuid4
from app.ipo.schemas import (
    IPOApplication,
    IPOApplicationCreate,
    IPOApplicationUpdate,
)


def get_upcoming_ipos(refresh: bool = False) -> IPOListResponse:
    if refresh or not IPO_FILE.exists():
        refresh_upcoming_ipos()

    with IPO_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    return IPOListResponse(
        updated_at=data.get("updated_at"),
        count=len(data.get("ipos", [])),
        ipos=data.get("ipos", []),
    )


def _ensure_applied_file() -> None:
    APPLIED_IPO_FILE.parent.mkdir(parents=True, exist_ok=True)

    if not APPLIED_IPO_FILE.exists():
        _write_applied_data({"applications": []})


def _read_applied_data() -> dict:
    _ensure_applied_file()

    with APPLIED_IPO_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data.get("applications"), list):
        raise ValueError("Invalid applied IPO data.")

    return data


def _write_applied_data(data: dict) -> None:
    APPLIED_IPO_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = APPLIED_IPO_FILE.with_suffix(".tmp")

    try:
        with temp_file.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
        temp_file.replace(APPLIED_IPO_FILE)
    finally:
        if temp_file.exists():
            temp_file.unlink()


def get_applied_ipos() -> list[IPOApplication]:
    data = _read_applied_data()
    return [
        IPOApplication.model_validate(item)
        for item in data["applications"]
    ]


def create_applied_ipo(
    application: IPOApplicationCreate,
) -> IPOApplication:
    data = _read_applied_data()
    record = application.model_dump(mode="json")
    record["id"] = str(uuid4())

    created = IPOApplication.model_validate(record)
    data["applications"].append(created.model_dump(mode="json"))
    _write_applied_data(data)

    return created


def update_applied_ipo(
    application_id: str,
    application: IPOApplicationUpdate,
) -> IPOApplication | None:
    data = _read_applied_data()

    for index, record in enumerate(data["applications"]):
        if record.get("id") == application_id:
            updated_data = application.model_dump(mode="json")
            updated_data["id"] = application_id

            updated = IPOApplication.model_validate(updated_data)
            data["applications"][index] = updated.model_dump(mode="json")
            _write_applied_data(data)
            return updated

    return None


def delete_applied_ipo(application_id: str) -> bool:
    data = _read_applied_data()
    records = data["applications"]

    remaining = [
        record for record in records
        if record.get("id") != application_id
    ]

    if len(remaining) == len(records):
        return False

    data["applications"] = remaining
    _write_applied_data(data)
    return True
