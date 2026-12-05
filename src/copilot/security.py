ROLE_ACCESS = {
    "analyst": ("public",),
    "compliance": ("public", "internal"),
}


def levels_for(role: str) -> tuple[str, ...]:
    return ROLE_ACCESS.get(role, ())
