from app.core.exceptions import ReputationRequirementNotMetError
from app.db.models.force import ForceModel
from app.schemas.contract import ContractResponse, ContractTerms


class NegotiationEngine:
    @staticmethod
    def validate_negotiation_offer(
        force: ForceModel,
        contract: ContractResponse,
        requested_terms: ContractTerms,
        scale: int = 1,
    ) -> ContractResponse:
        """
        Проверяет право отряда на согласование запрошенных условий контракта
        по правилам Hot Spots: Draconis Reach (стр. 27–28).
        """
        step_pairs = [
            ("base_pay_step", contract.terms.base_pay_step, requested_terms.base_pay_step),
            ("command_rights_step", contract.terms.command_rights_step, requested_terms.command_rights_step),
            ("salvage_rights_step", contract.terms.salvage_rights_step, requested_terms.salvage_rights_step),
            ("support_rights_step", contract.terms.support_rights_step, requested_terms.support_rights_step),
            ("transport_step", contract.terms.transport_step, requested_terms.transport_step),
        ]

        rules = contract.negotiation_rules or {}
        nonnegotiable = set(rules.get("nonnegotiable_fields", []))
        positive_steps_needed = 0
        sacrificed_steps = 0

        for field_name, base_step, req_step in step_pairs:
            if base_step is None or req_step is None:
                continue

            min_allowed = rules.get(f"min_{field_name}")
            if min_allowed is not None and req_step < min_allowed:
                raise ReputationRequirementNotMetError(
                    required=min_allowed,
                    current=req_step,
                )

            delta = req_step - base_step
            raw_field = field_name.replace("_step", "")
            if delta != 0 and (field_name in nonnegotiable or raw_field in nonnegotiable):
                raise ReputationRequirementNotMetError(
                    required=99,
                    current=force.reputation_score,
                )

            if delta > scale:
                # Maximum Term Increase: не более +1 шага на Scale
                raise ReputationRequirementNotMetError(
                    required=delta,
                    current=force.reputation_score,
                )

            if delta > 0:
                positive_steps_needed += delta
            elif delta < 0:
                sacrificed_steps += abs(delta)

        # Каждые 2 уступленных шага (макс. 4 шага = 2 обмена) компенсируют 1 шаг повышения
        bonus_steps_from_trade = min(sacrificed_steps, 4) // 2
        net_reputation_steps_required = max(0, positive_steps_needed - bonus_steps_from_trade)

        max_reputation_usable = min(force.reputation_score, 2 * scale)
        if net_reputation_steps_required > max_reputation_usable:
            raise ReputationRequirementNotMetError(
                required=net_reputation_steps_required,
                current=force.reputation_score,
            )

        return contract.model_copy(update={"terms": requested_terms})