# List Staff

## What it does

Lets a **system admin** view a page of the school's staff: all **directors and teachers**. The list can be filtered by name, phone number, or email, and sorted. It only reads data and changes nothing.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

The list never includes students. It also never includes system admins, so an admin can't see their own account or other admins' accounts here.

## What the admin can provide

All of this is optional. Without any of it, the admin gets the first 10 staff members, newest first.

| Information | What it does |
|---|---|
| First name | Shows only staff whose first name contains this text |
| Last name | Shows only staff whose last name contains this text |
| Phone number | Shows only staff whose phone number contains this text |
| Email address | Shows only staff whose email contains this text |
| Sort by | Created date (default), first name, last name, or status |
| Order | Ascending or descending (default: descending) |
| Skip | How many results to skip, from 0 to 1,000 (default 0) |
| Limit | How many results to return, from 1 to 100 (default 10) |

The system checks this information before searching:

- Each text filter must be 3 to 20 characters long. A filter made only of spaces is refused.
- Capital letters don't matter. Extra spaces in names and email are collapsed, and spaces in a phone number are removed.
- Filters match any part of the value, not only the beginning. Characters like `%`, `_` and `/` are treated as ordinary characters, not as wildcards.
- When several filters are given, a person must match **all** of them.
- Staff with the same sort value are always ordered by their internal ID, in the same direction as the chosen order, so the order is stable between requests.
- Sorting by status is alphabetical by the status name.

## What the admin gets back

A page of results with these details for each person:

- ID
- First name, last name, and middle name
- Role (director or teacher)
- Status

The page also reports:

- the total number of matching staff
- the skip and limit that were used
- whether more results exist after this page

Email, phone number, address, and password details are never included. Staff are listed whatever their status: active, inactive, or pending activation.

If nobody matches, the admin gets an empty list with a total of 0. This is not an error.

## When it doesn't work

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| A filter is too short, too long, or only spaces; the sort field or order is not one of the allowed values; skip or limit is outside its range | Refused, with a message saying which parameter is wrong |
| The admin has sent too many requests too quickly (more than 15 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. No technical details are shown to the user |

## Rules to be aware of

- Only directors and teachers are listed, and system admins and students are always excluded.
- No status filtering is applied, so inactive and pending-activation staff appear in the list.
- Each admin is limited to 15 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.
- This function has no side effects. It sends no emails and changes no data.

## Known limitations

- **Paging depth is capped.** Skip can't exceed 1,000 and limit can't exceed 100, so paging reaches at most the first 1,100 results of a search. This is intentional for the project's small data size. To find a person beyond that, narrow the search with filters. On the last reachable page, "more results" can show as true even though the next page can't be requested.
- **The email filter can't be checked in the results.** Admins can filter by email, but the list doesn't show emails. To see a person's email, open their full profile.
- **System admins are not visible.** This list can't be used to view any system admin account.