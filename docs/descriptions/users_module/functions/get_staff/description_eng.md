# Get Staff

## What it does

Lets a **system admin** view the full details of one staff member: a **director** or a **teacher**. The admin picks the person by their user ID.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

Only staff can be viewed this way. System admins and students can't, even if the ID exists. Their IDs are treated as if no such staff member exists.

## What the admin provides

| Information | Required? |
|---|---|
| User ID of the staff member (a whole number from 1 to 2,147,483,647) | Yes |

## What the admin receives

| Information |
|---|
| ID |
| First name |
| Last name |
| Middle name (empty if none) |
| Role (director or teacher) |
| Account status |
| Date of birth |
| Home address (empty if none) |
| Phone number |
| Email address |
| Date and time the account was created |

The details never include a password or any other login secret.

Staff are returned in **any account status**: pending activation, active, or inactive.

## How it works

1. The system checks that the caller is a logged-in system admin.
2. It looks for a saved copy of this staff member's details in the cache (Redis).
3. If a saved copy exists, it is returned right away and the database is not asked.
4. If not, the staff member is loaded from the database, but only if their role is director or teacher.
5. The details are returned and a copy is saved in the cache for 15 minutes.

A person who isn't found is never saved in the cache.

## Caching

- Saved copies live for **15 minutes**.
- Redis is optional and non-authoritative. If it is switched off or can't be reached, the request still works and reads from the database.
- Staff and students use **separate cache entries**, so this function can never return a saved student record.
- Every change to a user removes that user's saved copy, so admins normally see fresh data (see the limitation below).

## When it doesn't work

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| The caller's own account is inactive | Refused (account inactive) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The user ID is not a whole number, or is outside 1 to 2,147,483,647 | Refused, with a message saying the ID is invalid |
| No user has this ID | Refused (user not found) |
| The user exists but is a system admin or a student | Refused (user not found), the same as an unknown ID |
| The admin has sent too many requests too quickly (more than 10 in one minute, including requests that end in "user not found") | Refused, and they must wait before trying again |
| An unexpected system problem | A general error, and no technical details are shown to the user |

Nothing is changed in any case. This function only reads data.

## Rules to be aware of

- Only directors and teachers can be viewed. Looking up an admin or a student ID gives the same "user not found" result as an unknown ID, so the answer doesn't reveal that the ID belongs to someone else.
- Inactive and pending activation staff can be viewed. The status is part of the result.
- Each admin is limited to 10 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.

## Known limitations

- **Cached details can be out of date for up to 15 minutes.** Every change to a user tries to remove that user's saved copy. If Redis can't be reached at that moment, the copy is not removed and nothing reports it. Once Redis is back, this function may return the old details until the saved copy expires. The database always holds the correct data, and this was accepted as a limitation for the learning project.
- **No way to tell "not staff" from "doesn't exist".** The admin gets the same "user not found" answer for both. To see a student, the admin must use the student view.