from django import forms

from .models import Report


class ReportForm(forms.ModelForm):
    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "What happened?"}),
    )

    class Meta:
        model = Report
        fields = ["reason"]
