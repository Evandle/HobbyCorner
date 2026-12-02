from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.hubs.models import Hub
from apps.profile.models import Profile, trust_rating_for
from apps.ratings.models import Rating

from .access import can_see
from .forms import ReportForm
from .models import Block, Report


def _person(username):
    return get_object_or_404(User, username=username, is_active=True)


def _visible_person(request, username):
    person = _person(username)
    if not can_see(request.user, person):
        raise Http404  # people you can't see simply don't exist for you
    return person


def _require_staff(user):
    if not user.is_staff:  # is_staff doubles as the moderator flag
        raise PermissionDenied


@login_required(login_url="login:login")
def person(request, username):
    person = _visible_person(request, username)
    is_self = person.pk == request.user.pk
    profile = Profile.objects.select_related("location").filter(user=person).first()
    shared_hubs = (
        Hub.objects.filter(status=Hub.Status.APPROVED, memberships__user=request.user)
        .filter(memberships__user=person)
        .order_by("name")
    )
    return render(request, "safety/person.html", {
        "person": person,
        "profile": profile,
        "is_self": is_self,
        "trust_rating": trust_rating_for(person),
        "interests": list(profile.interests.all()) if profile else [],
        "shared_hubs": list(shared_hubs),
        "my_rating": None if is_self else Rating.objects.filter(rater=request.user, rated_user=person).first(),
        "i_blocked": Block.objects.filter(blocker=request.user, blocked=person).exists(),
    })


@login_required(login_url="login:login")
def report_person(request, username):
    person = _visible_person(request, username)
    if person.pk == request.user.pk:
        raise Http404
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            already_open = Report.objects.filter(
                reporter=request.user, reported_user=person, status=Report.Status.PENDING
            ).exists()
            if already_open:
                messages.info(request, "You already have an open report about this person. A moderator will review it.")
            else:
                report = form.save(commit=False)
                report.reporter = request.user
                report.reported_user = person
                report.save()
                messages.success(request, "Thank you. A moderator will review your report.")
            return redirect("safety:person", username=person.username)
    else:
        form = ReportForm()
    return render(request, "safety/report_form.html", {"form": form, "person": person})


@login_required(login_url="login:login")
@require_POST
def block_person(request, username):
    person = _visible_person(request, username)
    if person.pk == request.user.pk:
        return HttpResponseBadRequest("You can't block yourself.")
    Block.objects.get_or_create(blocker=request.user, blocked=person)
    messages.info(request, "Blocked. Their messages and meetups are hidden from you.")
    return redirect("safety:person", username=person.username)


@login_required(login_url="login:login")
@require_POST
def unblock_person(request, username):
    person = _person(username)
    Block.objects.filter(blocker=request.user, blocked=person).delete()
    messages.info(request, "Unblocked.")
    # They may have blocked you since, in which case their page is gone for you.
    if can_see(request.user, person):
        return redirect("safety:person", username=person.username)
    return redirect("hubs:list")


@login_required(login_url="login:login")
def review_reports(request):
    _require_staff(request.user)
    pending = Report.objects.filter(status=Report.Status.PENDING).select_related("reporter", "reported_user")
    return render(request, "safety/review.html", {"pending": pending})


def _decide(request, report_id, new_status):
    _require_staff(request.user)
    with transaction.atomic():
        # Locked, so two moderators can't both decide the same report.
        report = get_object_or_404(Report.objects.select_for_update(), pk=report_id, status=Report.Status.PENDING)
        report.status = new_status
        report.save(update_fields=["status"])
    messages.success(request, "Report upheld." if new_status == Report.Status.REVIEWED else "Report dismissed.")
    return redirect("safety:review")


@login_required(login_url="login:login")
@require_POST
def uphold_report(request, report_id):
    return _decide(request, report_id, Report.Status.REVIEWED)


@login_required(login_url="login:login")
@require_POST
def dismiss_report(request, report_id):
    return _decide(request, report_id, Report.Status.DISMISSED)
