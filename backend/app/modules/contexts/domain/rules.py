from app.modules.contexts.domain.entities import ContextValues


def find_context_problems(values: ContextValues) -> list[dict]:
    problems = []

    def reject(field: str, issue: str) -> None:
        problems.append({"field": field, "issue": issue})

    if not values.name.strip():
        reject("name", "empty")
    if not values.icon.strip():
        reject("icon", "empty")
    if not values.allowed_activity_types:
        reject("allowed_activity_types", "empty")
    if len(set(values.allowed_activity_types)) != len(values.allowed_activity_types):
        reject("allowed_activity_types", "duplicated")
    # La base también lo exige, pero acá se responde 422 en vez de un 500.
    if values.auto_activation and values.location is None:
        reject("location", "required_for_auto_activation")
    return problems
