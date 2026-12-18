
from functools import lru_cache

from app.core.rules import BusinessRules, load_rules


@lru_cache(maxsize=1)
def get_business_rules() -> BusinessRules:
    """Load business rules once and reuse them across requests."""
    return load_rules()
