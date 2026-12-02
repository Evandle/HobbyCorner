from apps.hubs.models import Hub

from .models import Block


def shares_hub(a, b):
    """True if both people belong to at least one approved Hub."""
    return (
        Hub.objects.filter(status=Hub.Status.APPROVED, memberships__user=a)
        .filter(memberships__user=b)  # a second filter() = a second join: the SAME Hub for both
        .exists()
    )


def can_see(viewer, other):
    """You can see yourself, and people you share an approved Hub with, unless they blocked you."""
    if viewer.pk == other.pk:
        return True
    if Block.objects.filter(blocker=other, blocked=viewer).exists():
        return False
    return shares_hub(viewer, other)
