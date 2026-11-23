from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.hubs.models import Hub, HubMembership

from .models import Meetup
from .queries import PLANNING_WINDOW

INPUT_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"]  # what <input type="datetime-local"> sends


class MeetupForm(forms.ModelForm):
    scheduled_time = forms.DateTimeField(
        label="Date and time",
        input_formats=INPUT_FORMATS,
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local", "class": "form-control"}, format="%Y-%m-%dT%H:%M"
        ),
    )

    class Meta:
        model = Meetup
        fields = ["hub", "location", "scheduled_time"]
        labels = {"hub": "Hub", "location": "Campus area"}
        widgets = {
            "hub": forms.Select(attrs={"class": "form-select"}),
            "location": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        my_hubs = HubMembership.objects.filter(user=user).values("hub_id")
        # Only approved Hubs you belong to can be picked, so a forged id is simply "not a valid choice".
        self.fields["hub"].queryset = Hub.objects.filter(status=Hub.Status.APPROVED, pk__in=my_hubs).order_by("name")
        self.fields["hub"].empty_label = "Choose a Hub"
        self.fields["location"].empty_label = "Choose a campus area"
        self.fields["scheduled_time"].help_text = (
            f"Campus time ({timezone.get_current_timezone_name()}), up to {PLANNING_WINDOW.days} days ahead."
        )

    def clean_scheduled_time(self):
        when = self.cleaned_data["scheduled_time"]
        now = timezone.now()
        if when <= now:
            raise ValidationError("Pick a time in the future.")
        if when > now + PLANNING_WINDOW:
            raise ValidationError(f"Please plan no more than {PLANNING_WINDOW.days} days ahead.")
        return when

    def clean(self):
        cleaned = super().clean()
        hub, location, when = cleaned.get("hub"), cleaned.get("location"), cleaned.get("scheduled_time")
        if hub and location and when and Meetup.objects.filter(hub=hub, location=location, scheduled_time=when).exists():
            raise ValidationError("This meetup is already planned.")
        return cleaned
