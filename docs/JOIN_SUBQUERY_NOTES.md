# JOIN and SUBQUERY: notes for the video

Both screens are in the Hubs slice: Hubs page -> "My Hubs" (JOIN) and "Suggested" (SUBQUERY).
ORM code: apps/hubs/queries.py. SQL helper: apps/shared/sqlpreview.py.

## Step 3: table relationships

| | JOIN (My Hubs) | SUBQUERY (Suggested Hubs) |
|---|---|---|
| Main table | hubs | hubs |
| Related table | auth_user (the requester) | hub_memberships (used inside the subqueries) |
| Primary key | hubs.id | hubs.id |
| Foreign key | hubs.requested_by_id -> auth_user.id | hub_memberships.hub_id -> hubs.id, hub_memberships.user_id -> auth_user.id |
| Relationship | One-to-Many: one user requests many Hubs | Many-to-Many: users <-> hubs, through hub_memberships |

## Equivalent SQL for the Supabase SQL Editor
Replace 1 with a real auth_user id (see the auth_user table in Table Editor).

JOIN
    SELECT h.id, h.name, h.category, u.username AS requested_by, h.created_at
    FROM hubs h
    INNER JOIN hub_memberships m ON m.hub_id = h.id
    INNER JOIN auth_user u ON u.id = h.requested_by_id
    WHERE m.user_id = 1 AND h.status = 'approved'
    ORDER BY h.name;

SUBQUERY
    SELECT h.id, h.name
    FROM hubs h
    WHERE h.status = 'approved'
      AND h.id IN (
            SELECT hub_id FROM hub_memberships
            WHERE user_id IN (
                  SELECT user_id FROM hub_memberships
                  WHERE hub_id IN (SELECT hub_id FROM hub_memberships WHERE user_id = 1)
                    AND user_id <> 1))
      AND h.id NOT IN (SELECT hub_id FROM hub_memberships WHERE user_id = 1);

## Demo data you need in Supabase first
Two or more accounts, one approved Hub that both joined, and another approved Hub that only
the second account joined. Log in as the first account: "My Hubs" shows the shared Hub, and
"Suggested" shows the other one.

## Video order (from the guide)
1. JOIN: open My Hubs -> tables (hubs + auth_user) -> click "View SQL" and the terminal output
   -> explain select_related("requested_by") = INNER JOIN.
2. SUBQUERY: open Suggested -> read the four levels on the page -> "View SQL" -> terminal output.
3. Supabase: Table Editor (hubs, hub_memberships, auth_user) -> run the two SQL queries above.
