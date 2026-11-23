"""The two database features required by the JOIN / SUBQUERY activity.

Keeping them here (not inside the views) lets the views, the tests and the
"View SQL" box all use exactly the same querysets.
"""
from django.db.models import Count, IntegerField, OuterRef, Subquery

from .models import Hub, HubMembership


def my_hubs_with_requester(user):
    # JOIN: hubs INNER JOIN auth_user (hubs.requested_by_id = auth_user.id).
    # select_related("requested_by") fetches each Hub together with the person
    # who requested it in ONE query. filter(memberships__user=...) adds a join to
    # hub_memberships so only the Hubs this user belongs to come back.
    return (
        Hub.objects.filter(memberships__user=user, status=Hub.Status.APPROVED)
        .select_related("requested_by")
        .order_by("name")
    )


def suggested_hubs(user):
    # SUBQUERY: three nested SELECTs feed one outer query.
    #   level 3 (innermost): the Hubs I belong to
    #   level 2: the other people who belong to any of those Hubs
    #   level 1: every Hub those people belong to
    #   outer:   approved Hubs in level 1 that I have not joined yet
    my_hub_ids = HubMembership.objects.filter(user=user).values("hub_id")
    fellow_member_ids = (
        HubMembership.objects.filter(hub_id__in=Subquery(my_hub_ids))
        .exclude(user=user)
        .values("user_id")
    )
    hubs_of_fellow_members = HubMembership.objects.filter(
        user_id__in=Subquery(fellow_member_ids)
    ).values("hub_id")

    # Correlated subquery: for each suggested Hub, how many of those people are in it.
    shared_count = (
        HubMembership.objects.filter(
            hub=OuterRef("pk"), user_id__in=Subquery(fellow_member_ids)
        )
        .order_by()
        .values("hub")
        .annotate(total=Count("pk"))
        .values("total")
    )

    return (
        Hub.objects.filter(
            status=Hub.Status.APPROVED, id__in=Subquery(hubs_of_fellow_members)
        )
        .exclude(id__in=Subquery(my_hub_ids))
        .annotate(shared_members=Subquery(shared_count, output_field=IntegerField()))
        .order_by("-shared_members", "name")
    )
