# Central settings for the enforcement system (demo values, not real law)
SPEED_LIMIT_KMH = 60
CURRENCY = "BDT"

# (max km/h over the limit, tier name, fine amount)
FINE_TIERS = [
    (10, "Minor", 500),
    (20, "Moderate", 1500),
    (40, "Serious", 3000),
    (9999, "Severe", 5000),
]

HELMET_FINE = 1000
EVIDENCE_DIR = "evidence"
