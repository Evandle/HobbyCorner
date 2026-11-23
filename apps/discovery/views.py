from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.hubs.models import Hub, HubMembership
from apps.locations.models import Location

from .forms import MeetupForm
from .models import Meetup, MeetupRSVP
from .queries import STILL_OPEN_FOR, upcoming_meetups

LARGEST_ID = 2**63 - 1
ANSWERS = {status.value for status in MeetupRSVP.Status}  # "going", "interested"


def _hub_id(raw):
    """A usable Hub id from ?hub=..., or None for anything else."""
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None
    return value if 1 <= value <= LARGEST_ID else None


def _redirect_back(request, fallback):
    """Back to the page the person clicked from, if that is a safe local URL."""
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(fallback)


@login_required(login_url="login:login")
def meetup_list(request):
    hub_id = _hub_id(request.GET.get("hub"))
    hub = Hub.objects.filter(pk=hub_id, status=Hub.Status.APPROVED).first() if hub_id else None
    return render(request, "discovery/discover.html", {
        "meetups": list(upcoming_meetups(request.user, hub_id=hub.id if hub else None)),
        "hub": hub,
        "now": timezone.now(),
        "has_place": Location.objects.filter(profiles__user=request.user).exists(),
    })


@login_required(login_url="login:login")
def plan_meetup(request):
    my_hubs = HubMembership.objects.filter(user=request.user, hub__status=Hub.Status.APPROVED)
    if not my_hubs.exists():
        messages.info(request, "Join a Hub first, then you can plan a meetup for it.")
        return redirect("hubs:list")

    if request.method == "POST":
        form = MeetupForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                meetup = form.save(commit=False)
                meetup.created_by = request.user
                meetup.save()
                # Whoever plans it is going; the planner can change that like anyone else.
                MeetupRSVP.objects.create(meetup=meetup, user=request.user, status=MeetupRSVP.Status.GOING)
            messages.success(request, "Meetup planned. You're marked as going.")
            return redirect("discovery:list")
    else:
        initial = {}
        hub_id = _hub_id(request.GET.get("hub"))
        if hub_id and my_hubs.filter(hub_id=hub_id).exists():
            initial["hub"] = hub_id
        form = MeetupForm(user=request.user, initial=initial)
    return render(request, "discovery/meetup_form.html", {"form": form})


@login_required(login_url="login:login")
@require_POST
def rsvp_meetup(request, meetup_id):
    meetup = get_object_or_404(
        Meetup,
        pk=meetup_id,
        hub__status=Hub.Status.APPROVED,
        scheduled_time__gte=timezone.now() - STILL_OPEN_FOR,
    )
    if not HubMembership.objects.filter(user=request.user, hub_id=meetup.hub_id).exists():
        raise PermissionDenied

    answer = request.POST.get("status", "")
    if answer == "none":
        MeetupRSVP.objects.filter(meetup=meetup, user=request.user).delete()
        messages.info(request, "Your answer was taken back.")
    elif answer in ANSWERS:
        MeetupRSVP.objects.update_or_create(meetup=meetup, user=request.user, defaults={"status": answer})
        messages.success(request, "Got it: you're going." if answer == "going" else "Got it: you're interested.")
    else:
        return HttpResponseBadRequest("Unknown answer.")
    return _redirect_back(request, "discovery:list")


@login_required(login_url="login:login")
@require_POST
def cancel_meetup(request, meetup_id):
    # Only the planner's own meetup: anyone else's is simply "not found".
    meetup = get_object_or_404(Meetup, pk=meetup_id, created_by=request.user)
    meetup.delete()  # the answers go with it
    messages.info(request, "Meetup cancelled.")
    return redirect("discovery:list")
