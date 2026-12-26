import hashlib
import json
from collections.abc import Iterable


def effective_allergens(
    profile_allergens: Iterable[str] | None,
    *extra_lists: Iterable[str] | None,
) -> tuple[str, ...]:
    """Union and normalize allergens across profile, cart exclusions, and request exclusions."""
    merged: set[str] = set()
    for group in (profile_allergens, *extra_lists):
        if not group:
            continue
        for item in group:
            cleaned = str(item).strip().lower()
            if cleaned:
                merged.add(cleaned)
    return tuple(sorted(merged))


def is_safe(
    veg_type: str,
    jain_friendly: bool,
    dish_allergens: Iterable[str] | None,
    diet: str,
    blocked_allergens: Iterable[str] | None,
) -> tuple[bool, str | None]:
    """Return (True, None) if dish passes allergen and diet rules, else (False, error_reason).

    Pure function shared by search, menu, add_to_cart, preview_order, and place_order.
    """
    blocked = {str(a).strip().lower() for a in (blocked_allergens or ()) if str(a).strip()}
    present = {str(a).strip().lower() for a in (dish_allergens or ()) if str(a).strip()}

    overlap = sorted(blocked & present)
    if overlap:
        return False, f"ALLERGEN_BLOCKED:{overlap[0]}"

    normalized_veg = veg_type.strip().lower()
    # WHY: Defense-in-depth — egg allergy blocks veg_type=egg even if allergen array ever omitted 'egg'.
    if "egg" in blocked and normalized_veg == "egg":
        return False, "ALLERGEN_BLOCKED:egg"

    normalized_diet = diet.strip().lower()
    if normalized_diet == "veg":
        if normalized_veg != "veg":
            return False, f"DIET_BLOCKED:veg ({normalized_veg})"
    elif normalized_diet == "jain":
        if normalized_veg != "veg" or not bool(jain_friendly):
            return False, "DIET_BLOCKED:jain"
    elif normalized_diet == "eggetarian":
        if normalized_veg not in ("veg", "egg"):
            return False, f"DIET_BLOCKED:eggetarian ({normalized_veg})"
    elif normalized_diet == "nonveg":
        pass
    else:
        # WHY: Fail closed on unrecognized diet values.
        return False, f"DIET_BLOCKED:unknown ({normalized_diet})"

    return True, None


def tighten_max_total(current: int | None, incoming: int | None) -> int | None:
    """Request spending caps may only tighten (take minimum), never loosen."""
    if current is None:
        return incoming
    if incoming is None:
        return current
    return min(current, incoming)


def compute_cart_hash(
    restaurant_id: str | None,
    items: Iterable[tuple[str, int]],
    total: int,
    max_total: int | None,
    exclude_allergens: Iterable[str] | None,
) -> str:
    """Deterministic SHA-256 fingerprint binding a confirmation to exact cart contents and limits."""
    payload = {
        "restaurant_id": restaurant_id,
        "items": sorted([[dish_id, int(qty)] for dish_id, qty in items]),
        "total": int(total),
        "max_total": max_total,
        "exclude_allergens": sorted({str(a).strip().lower() for a in (exclude_allergens or ())}),
    }
    encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
