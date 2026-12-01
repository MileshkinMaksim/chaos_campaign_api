class ChaosCampaignException(Exception):
    def __init__(self, message: str, code: str, extra: dict | None = None):
        self.message = message
        self.code = code
        self.extra = extra or {}
        super().__init__(self.message)

class InsufficientSupportPointsError(Exception):
    """Исключение при нехватке Support Points (SP)."""
    def __init__(self, required: int, available: int):
        self.required = required
        self.available = available
        self.message = f"Недостаточно SP: требуется {required}, доступно {available}"
        super().__init__(self.message)

class InvalidStartingForceConfigError(Exception):
    """Исключение при нарушении правил создания стартового отряда."""
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)

class InsufficientXPError(Exception):
    """Исключение при нехватке XP у пилота."""
    def __init__(self, required: int, available: int):
        self.required = required
        self.available = available
        self.message = f"Недостаточно XP: требуется {required}, доступно {available}"
        super().__init__(self.message)

class ReputationRequirementNotMetError(ChaosCampaignException):
    def __init__(self, required: int, current: int):
        self.required = required
        self.current = current
        super().__init__(
            message=f"Недостаточный уровень репутации: требуется {required}, текущая {current}",
            code="REPUTATION_REQUIREMENT_NOT_MET",
            extra={"required_reputation": required, "current_reputation": current},
        )