import json
import logging
from typing import Any, Dict, List, Optional
import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings
from app.schemas.contract import (
    CommandRights,
    ContractActionType,
    ContractResponse,
    ContractTerms,
    SalvageRights,
    SupportRights,
)

logger = logging.getLogger(__name__)


# Канонические контракты из книги BattleTech: Hot Spots - Draconis Reach
DEFAULT_DRACONIS_REACH_CONTRACTS: List[Dict[str, Any]] = [
    {
        "id": "181999A",
        "title": "HOT SPOT: ACHERNAR. OBJECTIVE RAID",
        "employer": "Loren Hansen, Duke of Tybalt",
        "location_hot_spot": "Achernar",
        "primary_terrain": "Wooded",
        "action_type": ContractActionType.EXPEDITION.value,
        "length_months": 6,
        "intensity_tracks": 5,
        "tags": ["Achernar", "Expedition", "Wooded", "Tybalt", "Federated Suns"],
        "briefing": "-",
        "terms": {
            "base_payment_percent": 110,
            "command_rights": CommandRights.INDEPENDENT.value,
            "salvage_rights": SalvageRights.PERCENT.value,
            "salvage_rights_percent": 40,
            "support_rights": SupportRights.STRAIGHT.value,
            "support_rights_percent": 80,
            "transport_coverage_percent": 100,
            "base_pay_step": 8,
            "command_rights_step": 11,
            "salvage_rights_step": 7,
            "support_rights_step": 6,
            "transport_step": 9,
        },
        "negotiation_rules": {"nonnegotiable_fields": ["action_type"]},
        "special_rules": {"victory": " If at least one of the defectors’ vehicles survives all tracks, this contract is a victory for the Tybalt player. If all the defectors’ vehicles are destroyed, Tybalt can still claim victory in the contract by winning both the Strike and the Retreat scenarios. The Home Guard player automatically is victorious if the Tybalt player does not meet the qualifications for victory. They are also victorious if they destroy 5 or more battlefield support units granted to the Tybalt player by the Command Complications Table."},
    },
    {
        "id": "181999B",
        "title": "HOT SPOT: ACHERNAR. PLANETARY DEFENSE",
        "employer": "Achernar Home Guard",
        "location_hot_spot": "Achernar",
        "primary_terrain": "Wooded",
        "action_type": ContractActionType.RETAINER.value,
        "length_months": 6,
        "intensity_tracks": 5,
        "tags": ["Achernar", "Retainer", "Defense", "Wooded", "Draconis Combine"],
        "briefing": "-",
        "terms": {
            "base_payment_percent": 100,
            "command_rights": CommandRights.LIAISON.value,
            "salvage_rights": SalvageRights.PERCENT.value,
            "salvage_rights_percent": 50,
            "support_rights": SupportRights.BATTLE.value,
            "support_rights_percent": 20,
            "transport_coverage_percent": 0,
            "base_pay_step": 7,
            "command_rights_step": 8,
            "salvage_rights_step": 8,
            "support_rights_step": 10,
            "transport_step": 5,
        },
        "negotiation_rules": {"nonnegotiable_fields": ["action_type"]},
        "special_rules": {"victory": " If at least one of the defectors’ vehicles survives all tracks, this contract is a victory for the Tybalt player. If all the defectors’ vehicles are destroyed, Tybalt can still claim victory in the contract by winning both the Strike and the Retreat scenarios. The Home Guard player automatically is victorious if the Tybalt player does not meet the qualifications for victory. They are also victorious if they destroy 5 or more battlefield support units granted to the Tybalt player by the Command Complications Table."},
    },
    {
        "id": "565634A",
        "title": "HOT SPOT: ALTA VISTA. HOLDING DOWN THE FORT",
        "employer": "Merchant Colonel Escobar of Clan Sea Fox",
        "location_hot_spot": "Alta Vista",
        "primary_terrain": "Urban",
        "action_type": ContractActionType.GARRISON.value,
        "length_months": 3,
        "intensity_tracks": 4,
        "tags": ["Alta Vista", "Garrison", "Urban", "Clan Sea Fox", "Trial of Possession"],
        "briefing": "-",
        "terms": {
            "base_payment_percent": 100,
            "command_rights": CommandRights.LIAISON.value,
            "salvage_rights": SalvageRights.PERCENT.value,
            "salvage_rights_percent": 50,
            "support_rights": SupportRights.STRAIGHT.value,
            "support_rights_percent": 0,
            "transport_coverage_percent": 100,
            "base_pay_step": 7,
            "command_rights_step": 8,
            "salvage_rights_step": 8,
            "support_rights_step": 1,
            "transport_step": 5,
        },
        "negotiation_rules": {
            "nonnegotiable_fields": ["action_type"],
            "min_command_rights_step": 8,
        },
        "special_rules": {
            "bonus": "Escobar offers a special battlefield loss term. The mercenary can purchase one ’Mech of the same class as any ’Mech lost in battle during this contract, for half purchase price. He can do this once per weight class (light, medium, heavy, assault).",
            "victory": "Escobar’s player is deemed to be victorious in this contract if they successfully complete half or more of the Meeting Engagement tracks and do not break contract. The Raven player is victorious if they win the Extraction track. If the Raven player is detained by Clan Sea Fox or if the Raven player wins more of the Meeting Engagement tracks but declines to play the Extraction track or does not successfully complete the Extraction track, then there is no victor in this hot spot.",
        },
    },
    {
        "id": "565634B",
        "title": "HOT SPOT: ALTA VISTA. MILITANT ARCHAEOLOGY",
        "employer": "Alliance Industries Diversified",
        "location_hot_spot": "Alta Vista",
        "primary_terrain": "Urban",
        "action_type": ContractActionType.RAID.value,
        "length_months": 3,
        "intensity_tracks": 4,
        "tags": ["Alta Vista", "Raid", "Urban", "Raven Alliance","Trial of Possession"],
        "briefing": "-",
        "terms": {
            "base_payment_percent": 100,
            "command_rights": CommandRights.LIAISON.value,
            "salvage_rights": SalvageRights.FULL.value,
            "salvage_rights_percent": 100,
            "support_rights": SupportRights.STRAIGHT.value,
            "support_rights_percent": 0,
            "transport_coverage_percent": 100,
            "base_pay_step": 7,
            "command_rights_step": 8,
            "salvage_rights_step": 13,
            "support_rights_step": 1,
            "transport_step": 9,
        },
        "negotiation_rules": {"nonnegotiable_fields": ["action_type", "command_rights"]},
        "special_rules": {
            "bonus": "Escobar offers a special battlefield loss term. The mercenary can purchase one ’Mech of the same class as any ’Mech lost in battle during this contract, for half purchase price. He can do this once per weight class (light, medium, heavy, assault).",
            "victory": "Escobar’s player is deemed to be victorious in this contract if they successfully complete half or more of the Meeting Engagement tracks and do not break contract. The Raven player is victorious if they win the Extraction track. If the Raven player is detained by Clan Sea Fox or if the Raven player wins more of the Meeting Engagement tracks but declines to play the Extraction track or does not successfully complete the Extraction track, then there is no victor in this hot spot.",
        },
    },
]


class S3ContractStorage:
    """Нереляционное хранилище JSON-шаблонов контрактов поверх S3 (MinIO / AWS S3)."""

    INDEX_KEY = "contracts/index.json"
    PREFIX = "contracts/templates/"

    def __init__(self) -> None:
        self.bucket_name = settings.S3_BUCKET_NAME
        self._memory_store: Dict[str, Dict[str, Any]] = {
            item["id"]: item for item in DEFAULT_DRACONIS_REACH_CONTRACTS
        }
        self._s3_available: Optional[bool] = None
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION_NAME,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                connect_timeout=2,
                read_timeout=3,
            ),
        )
        
    def _ensure_bucket_and_seed(self) -> bool:
        if self._s3_available is not None:
            return self._s3_available

        try:
            try:
                self._client.head_bucket(Bucket=self.bucket_name)
            except ClientError as exc:
                error_code = str(exc.response.get("Error", {}).get("Code", ""))
                if error_code in ("404", "NoSuchBucket"):
                    create_kwargs: dict[str, Any] = {"Bucket": self.bucket_name}
                    if settings.S3_REGION_NAME and settings.S3_REGION_NAME != "us-east-1":
                        create_kwargs["CreateBucketConfiguration"] = {
                            "LocationConstraint": settings.S3_REGION_NAME
                        }
                    try:
                        self._client.create_bucket(**create_kwargs)
                    except ClientError as create_exc:
                        create_code = str(create_exc.response.get("Error", {}).get("Code", ""))
                        if create_code not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
                            raise
                else:
                    raise

            try:
                self._client.head_object(Bucket=self.bucket_name, Key=self.INDEX_KEY)
            except ClientError:
                self._seed_default_contracts()

            self._s3_available = True
        except (BotoCoreError, ClientError, Exception) as exc:
            logger.warning("S3 недоступен (%s), используется in-memory fallback хранилище.", exc)
            self._s3_available = False

        return self._s3_available

    def _seed_default_contracts(self) -> None:
        index_items = []
        for contract in DEFAULT_DRACONIS_REACH_CONTRACTS:
            cid = contract["id"]
            key = f"{self.PREFIX}{cid}.json"
            self._client.put_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=key,
                Body=json.dumps(contract, ensure_ascii=False, indent=2).encode("utf-8"),
                ContentType="application/json",
            )
            index_items.append({
                "id": cid,
                "s3_key": key,
                "employer": contract["employer"],
                "location_hot_spot": contract["location_hot_spot"],
                "action_type": contract.get("action_type", ""),
                "tags": contract.get("tags", []),
            })

        self._client.put_object(
            Bucket=settings.S3_BUCKET_NAME,
            Key=self.INDEX_KEY,
            Body=json.dumps({"contracts": index_items}, ensure_ascii=False, indent=2).encode("utf-8"),
            ContentType="application/json",
        )

    def save_contract(self, contract_data: Dict[str, Any]) -> ContractResponse:
        cid = contract_data["id"]
        self._memory_store[cid] = contract_data

        if self._ensure_bucket_and_seed():
            key = f"{self.PREFIX}{cid}.json"
            self._client.put_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=key,
                Body=json.dumps(contract_data, ensure_ascii=False, indent=2).encode("utf-8"),
                ContentType="application/json",
            )
            index = [item for item in self._load_index() if item["id"] != cid]
            index.append({
                "id": cid,
                "s3_key": key,
                "employer": contract_data["employer"],
                "location_hot_spot": contract_data["location_hot_spot"],
                "action_type": contract_data.get("action_type", ""),
                "tags": contract_data.get("tags", []),
            })
            self._client.put_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=self.INDEX_KEY,
                Body=json.dumps({"contracts": index}, ensure_ascii=False, indent=2).encode("utf-8"),
                ContentType="application/json",
            )

        return ContractResponse(**contract_data)
    
    def _load_index(self) -> List[Dict[str, Any]]:
        if not self._ensure_bucket_and_seed():
            return list(self._memory_store.values())

        obj = self._client.get_object(Bucket=settings.S3_BUCKET_NAME, Key=self.INDEX_KEY)
        payload = json.loads(obj["Body"].read().decode("utf-8"))
        return payload.get("contracts", [])

    def get_contract_by_id(self, contract_id: str) -> Optional[ContractResponse]:
        """Загружает полный JSON контракта из S3 по его ID."""
        if not self._ensure_bucket_and_seed():
            raw = self._memory_store.get(contract_id)
            return ContractResponse(**raw) if raw else None

        key = f"{self.PREFIX}{contract_id}.json"
        try:
            obj = self._client.get_object(Bucket=settings.S3_BUCKET_NAME, Key=key)
            raw = json.loads(obj["Body"].read().decode("utf-8"))
            return ContractResponse(**raw)
        except ClientError:
            return None

    def list_available_contracts(
        self,
        employer: Optional[str] = None,
        location_hot_spot: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> List[ContractResponse]:
        """Фильтрует контракты по индексу S3 и возвращает полные карточки."""
        index_entries = self._load_index()
        matched_ids: List[str] = []

        for entry in index_entries:
            if employer:
                emp_query = employer.value if hasattr(employer, "value") else str(employer)
                emp_match = emp_query.lower() in entry.get("employer", "").lower()
                tag_match = any(emp_query.lower() in t.lower() for t in entry.get("tags", []))
                if not (emp_match or tag_match):
                    continue
            if location_hot_spot and location_hot_spot.lower() not in entry.get("location_hot_spot", "").lower():
                continue
            if tag:
                tags_lower = [t.lower() for t in entry.get("tags", [])]
                if tag.lower() not in tags_lower:
                    continue
            matched_ids.append(entry["id"])

        results: List[ContractResponse] = []
        for cid in matched_ids:
            contract = self.get_contract_by_id(cid)
            if contract and not contract.is_signed:
                results.append(contract)
        return results


s3_contract_storage = S3ContractStorage()