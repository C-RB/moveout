from app.modules.rules.domain.entities import FREQUENT_USE, LONG_SESSION, RuleValues

# Parámetro → mínimo aceptado, por tipo (Anexo A.3).
PARAMETERS = {
    LONG_SESSION: {"max_minutes": 1, "rest_minutes": 0},
    FREQUENT_USE: {"max_usage_minutes": 1, "window_minutes": 1},
}


def find_rule_problems(values: RuleValues) -> list[dict]:
    problems = []

    def reject(field: str, issue: str) -> None:
        problems.append({"field": field, "issue": issue})

    if not values.app_packages:
        reject("app_packages", "empty")
    if len(set(values.app_packages)) != len(values.app_packages):
        reject("app_packages", "duplicated")

    for rule_type, parameters in PARAMETERS.items():
        for field, minimum in parameters.items():
            value = getattr(values, field)
            if rule_type != values.type:
                if value is not None:
                    reject(field, "not_allowed_for_type")
            elif value is None:
                reject(field, "required")
            elif value < minimum:
                reject(field, "too_small")
    return problems
