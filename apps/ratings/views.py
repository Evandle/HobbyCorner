from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.safety.access import can_see

from .forms import RatingForm
from .models import Rating


@login_required(login_url="login:login")
@require_POST
def rate_person(request, username):
    person = get_object_or_404(User, username=username, is_active=True)
    if person.pk == request.user.pk or not can_see(request.user, person):
        raise Http404  # not yourself, and only people you share a Hub with
    form = RatingForm(request.POST)
    if form.is_valid():
        # One rating per pair: rating again replaces the old one.
        Rating.objects.update_or_create(
            rater=request.user,
            rated_user=person,
            defaults={"score": form.cleaned_data["score"], "comment": form.cleaned_data["comment"]},
        )
        messages.success(request, "Thanks, your rating was saved.")
    else:
        messages.warning(request, "Please choose a score from 1 to 5 (and keep any comment under 300 characters).")
    return redirect("safety:person", username=person.username)
