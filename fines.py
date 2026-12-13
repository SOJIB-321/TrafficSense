from config import SPEED_LIMIT_KMH, FINE_TIERS, HELMET_FINE


def speed_fine(speed_kmh, limit=SPEED_LIMIT_KMH):
    """Return (tier, amount, km/h over the limit), or None if not speeding."""
    over = speed_kmh - limit
    if over <= 0:
        return None
    for max_over, tier, amount in FINE_TIERS:
        if over <= max_over:
            return tier, amount, round(over, 1)


def helmet_fine():
    return "Helmet", HELMET_FINE, 0
