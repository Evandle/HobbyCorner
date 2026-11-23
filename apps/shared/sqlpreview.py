"""Show the SQL that Django generates for a queryset (used by the JOIN and
SUBQUERY screens so the generated SQL can be demonstrated).

Only active while DEBUG is on, so nothing is printed or shown in production.
"""
import re

from django.conf import settings

# Break the SQL into readable lines before each clause and after each "(".
_BREAK = re.compile(
    r"(?:\s+|(?<=\())(?=(?:SELECT|FROM|INNER JOIN|LEFT OUTER JOIN|WHERE|AND|ORDER BY|GROUP BY)\b)"
)


def _literal(value):
    """Write a query parameter the way you would type it in the SQL Editor."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def readable_sql(queryset):
    """The queryset's SQL, indented by nesting level, with parameters filled in."""
    sql, params = queryset.query.sql_with_params()
    depth = 0
    lines = []
    for chunk in _BREAK.split(sql):
        lines.append("  " * max(depth, 0) + chunk)
        depth += chunk.count("(") - chunk.count(")")
    text = "\n".join(lines)
    if params:
        text = text % tuple(_literal(p) for p in params)
    return text


def show_sql(label, queryset):
    """Print the SQL to the terminal and return it for the page's 'View SQL' box."""
    if not settings.DEBUG:
        return ""
    sql = readable_sql(queryset)
    print(f"\n=== {label} ===\n{sql}\n")
    return sql
