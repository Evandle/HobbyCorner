import inspect

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.shared.sqlpreview import show_sql

from .queries import my_hubs_with_requester, suggested_hubs


def _source(function):
    try:
        return inspect.getsource(function)
    except OSError:
        return ""


@login_required(login_url="login:login")
def my_hubs(request):
    """JOIN screen: my Hubs, each shown together with the user who requested it."""
    hubs = my_hubs_with_requester(request.user)
    return render(request, "hubs/my_hubs.html", {
        "hubs": hubs,
        "sql": show_sql("JOIN - My Hubs with requester", hubs),
        "orm": _source(my_hubs_with_requester),
    })


@login_required(login_url="login:login")
def suggested(request):
    """SUBQUERY screen: Hubs joined by people who share a Hub with me."""
    hubs = suggested_hubs(request.user)
    return render(request, "hubs/suggested_hubs.html", {
        "hubs": hubs,
        "sql": show_sql("SUBQUERY - Suggested Hubs", hubs),
        "orm": _source(suggested_hubs),
    })
