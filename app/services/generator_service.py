import random
import uuid
from app.schemas.contract import (
    CommandRights,
    ContractActionType,
    ContractResponse,
    ContractTerms,
    SalvageRights,
    SupportRights,
)
from app.schemas.force import Faction
from app.services.s3_contract_storage import s3_contract_storage

HOT_SPOTS = [
    ("Alshain", "Arctic"),
    ("Buckminster", "Urban"),
    ("Luthien", "Wooded"),
    ("Pesht", "Mountainous"),
    ("Misery", "Desert"),
]


class GeneratorService:
    @staticmethod
    def generate_random_contract(
        employer: Faction | None = None,
        target_faction: Faction | None = None,
    ) -> ContractResponse:
        location, terrain = random.choice(HOT_SPOTS)
        emp_name = (employer or random.choice(list(Faction))).value
        action_type = random.choice(list(ContractActionType))
        contract_id = f"GEN-{uuid.uuid4().hex[:6].upper()}"

        base_step = random.choice([6, 7, 8])
        base_pay_map = {6: 90, 7: 100, 8: 110}

        terms = ContractTerms(
            base_payment_percent=base_pay_map[base_step],
            command_rights=CommandRights.LIAISON,
            salvage_rights=SalvageRights.PERCENT,
            salvage_rights_percent=40,
            support_rights=SupportRights.STRAIGHT,
            support_rights_percent=80,
            transport_coverage_percent=75,
            base_pay_step=base_step,
            command_rights_step=8,
            salvage_rights_step=7,
            support_rights_step=6,
            transport_step=8,
        )

        contract_data = {
            "id": contract_id,
            "title": f"HOT SPOT: {location.upper()}. {action_type.value.upper()}",
            "employer": emp_name,
            "location_hot_spot": location,
            "primary_terrain": terrain,
            "action_type": action_type.value,
            "length_months": random.choice([3, 4, 6]),
            "intensity_tracks": random.choice([3, 4, 5]),
            "tags": [location, action_type.value, terrain, emp_name],
            "briefing": f"Оперативное развёртывание в системе {location} ({terrain}).",
            "terms": terms.model_dump(mode="json"),
            "negotiation_rules": {"nonnegotiable_fields": ["action_type"]},
            "special_rules": {
                "victory": "Победа присуждается при успешном выполнении большинства боевых треков контракта."
            },
        }
        return s3_contract_storage.save_contract(contract_data)