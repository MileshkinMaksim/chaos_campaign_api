import pytest
from httpx import AsyncClient
from app.config import settings
from app.db.models.force import ForceModel


async def test_negotiate_contract_success(
    client: AsyncClient, auth_headers: dict, test_force: ForceModel
):
    contract_id = "181999A"  # Базовый base_pay_step = 8 (110%), повышаем на +1 шаг -> 9 (120%)
    negotiation_payload = {
        "scale": 1,
        "requested_terms": {
            "base_payment_percent": 120,
            "command_rights": "Independent",
            "salvage_rights": "Percent",
            "salvage_rights_percent": 40,
            "support_rights": "Straight",
            "support_rights_percent": 80,
            "transport_coverage_percent": 100,
            "base_pay_step": 9,
            "command_rights_step": 11,
            "salvage_rights_step": 7,
            "support_rights_step": 6,
            "transport_step": 9,
        },
    }

    response = await client.post(
        f"{settings.API_V1_STR}/contracts/{contract_id}/negotiate?force_id={test_force.id}",
        json=negotiation_payload,
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["terms"]["base_payment_percent"] == 120


async def test_negotiate_contract_insufficient_reputation(
    client: AsyncClient, auth_headers: dict, test_force: ForceModel, test_db
):
    test_force.reputation_score = 0
    test_db.add(test_force)
    await test_db.flush()

    contract_id = "181999A"
    negotiation_payload = {
        "scale": 1,
        "requested_terms": {
            "base_payment_percent": 120,
            "command_rights": "Independent",
            "salvage_rights": "Percent",
            "salvage_rights_percent": 40,
            "support_rights": "Straight",
            "support_rights_percent": 80,
            "transport_coverage_percent": 100,
            "base_pay_step": 9,
            "command_rights_step": 11,
            "salvage_rights_step": 7,
            "support_rights_step": 6,
            "transport_step": 9,
        },
    }

    response = await client.post(
        f"{settings.API_V1_STR}/contracts/{contract_id}/negotiate?force_id={test_force.id}",
        json=negotiation_payload,
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["error_code"] == "REPUTATION_REQUIREMENT_NOT_MET"