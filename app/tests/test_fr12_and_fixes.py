from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.security import create_access_token, get_password_hash
from app.db.models.force import ForceModel, MechUnitModel
from app.db.models.user import UserModel
from app.schemas.force import UnitStatus, WeightClass


async def test_pilot_idor_protection(
    client: AsyncClient,
    test_force: ForceModel,
    test_db: AsyncSession,
):
    """Чужой командир не может просматривать и прокачивать пилота другого игрока."""
    intruder = UserModel(username="intruder_cmd", hashed_password=get_password_hash("secret123"))
    test_db.add(intruder)
    await test_db.flush()
    intruder_headers = {"Authorization": f"Bearer {create_access_token(subject=intruder.id)}"}

    pilot = test_force.pilots[0]
    res_get = await client.get(f"{settings.API_V1_STR}/pilots/{pilot.id}", headers=intruder_headers)
    assert res_get.status_code == 404

    res_upg = await client.post(
        f"{settings.API_V1_STR}/pilots/{pilot.id}/upgrade",
        json={"upgrade_type": "gunnery"},
        headers=intruder_headers,
    )
    assert res_upg.status_code == 404


async def test_negotiate_insufficient_reputation_error_code(
    client: AsyncClient,
    auth_headers: dict,
    test_force: ForceModel,
    test_db: AsyncSession,
):
    """При нехватке репутации возвращается 400 с верхнеуровневым error_code."""
    test_force.reputation_score = 0
    test_db.add(test_force)
    await test_db.flush()

    offer = {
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
        f"{settings.API_V1_STR}/contracts/181999A/negotiate",
        params={"force_id": test_force.id},
        json=offer,
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REPUTATION_REQUIREMENT_NOT_MET"


async def test_fr12_scrap_and_sell_units(
    client: AsyncClient,
    auth_headers: dict,
    test_force: ForceModel,
    test_db: AsyncSession,
):
    """FR-12: Продажа мехов возвращает BV2 // 2 SP, утилизация Truly destroyed даёт 0 SP."""
    wreck = MechUnitModel(
        force_id=test_force.id,
        chassis="Locust",
        model="LCT-1V",
        tonnage=20,
        weight_class=WeightClass.LIGHT,
        bv2=432,
        status=UnitStatus.TRULY_DESTROYED,
    )
    test_db.add(wreck)
    await test_db.flush()

    initial_sp = test_force.support_points
    operational_unit = test_force.units[0]  # Starslayer STY-3C, bv2=1508

    # 1. Утилизация Truly destroyed -> +0 SP
    res_wreck = await client.post(
        f"{settings.API_V1_STR}/logistics/scrap",
        params={"force_id": test_force.id},
        json={"unit_id": wreck.id},
        headers=auth_headers,
    )
    assert res_wreck.status_code == 200
    assert res_wreck.json()["support_points"] == initial_sp

    # 2. Продажа уцелевшего меха -> +754 SP (1508 // 2)
    res_sell = await client.post(
        f"{settings.API_V1_STR}/logistics/scrap",
        params={"force_id": test_force.id},
        json={"unit_id": operational_unit.id},
        headers=auth_headers,
    )
    assert res_sell.status_code == 200
    data = res_sell.json()
    assert data["support_points"] == initial_sp + (operational_unit.bv2 // 2)
    assert len(data["units"]) == 0


async def test_fr12_dismiss_pilot_unassigns_mech(
    client: AsyncClient,
    auth_headers: dict,
    test_force: ForceModel,
):
    """FR-12: Увольнение пилота отвязывает его от меха и удаляет из ростера."""
    pilot = test_force.pilots[0]
    unit = test_force.units[0]

    await client.post(
        f"{settings.API_V1_STR}/forces/{test_force.id}/assign-pilot",
        json={"unit_id": unit.id, "pilot_id": pilot.id},
        headers=auth_headers,
    )

    res = await client.delete(
        f"{settings.API_V1_STR}/pilots/{pilot.id}",
        headers=auth_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["pilots"]) == 1
    assert data["units"][0]["assigned_pilot_id"] is None