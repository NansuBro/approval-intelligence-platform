"""Delegation of Authority policy (assumed, synthetic). One source of truth."""

# (approval level, maximum amount that level can approve), in USD
DOA_LIMITS = [(1, 5_000), (2, 25_000), (3, 100_000), (4, 500_000), (5, float("inf"))]


def required_level(amount):
    for level, limit in DOA_LIMITS:
        if amount <= limit:
            return level