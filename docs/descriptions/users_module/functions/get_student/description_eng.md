# Get Student

## What it does

Lets a **system admin** open the full profile of one student by their ID. It is read-only: nothing in the system changes when it is used.

## Who can use it

Only system admins. Directors, teachers, students, and anyone not logged in are refused.

## What the admin provides

Only the student's ID, which is part of the address of the request. It must be a whole number from 1 to 2,147,483,647. Anything else (zero, a negative number, a number that is too large, or text) is refused before the system looks for the student.

## What the admin receives

| Information | Notes |
|---|---|
| ID | |
| First name, last name | |
| Middle name | Empty if the student has none |
| Role | Always "student" |
| Status | See below |
| Date of birth | |
| Home address | Empty if not provided |
| Phone number | |
| Email address | |
| Date and time the account was created | |

The response never includes a password or any password data.

The student can have **any** status: pending activation, active, inactive, expelled, withdrawn, or graduated. This function does not hide students based on their status.

## How it works

1. The system first looks for a saved copy of this student's details in the cache (Redis, a fast temporary storage). If one is found, it is returned immediately.
2. If there is no saved copy, the system looks the student up in the database. Only users with the role **student** are considered.
3. If the student is found, their details are saved in the cache for **15 minutes** and returned to the admin.

When a student's data is changed through the system (identity, email, account status, graduation, withdrawal, expulsion), the saved copy is deleted, so the next request reads fresh data.

If the cache is unavailable, the system quietly reads from the database instead. The admin still gets an answer, just not from the cache.

## When it doesn't work

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The ID is not a whole number from 1 to 2,147,483,647 | Refused, with a message saying the ID is invalid |
| No user has this ID | Refused (user not found) |
| A user with this ID exists, but is not a student (admin, director, or teacher) | Refused (user not found) |
| The admin has sent too many requests too quickly (more than 10 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error, with no technical details shown to the user |

A non-student user and a missing user give exactly the same answer. This function does not reveal whether a staff member or admin exists under that ID. Staff are looked up through their own function.

## Rules to be aware of

- Only users with the role student can be found here, whatever their status.
- Each admin is limited to 10 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.
- Requests that end with "user not found" also count toward the limit.

## Known limitations

- **Data can be up to 15 minutes old if it was changed outside the system's own functions.** The saved copy is deleted when data is changed through the system, but a direct edit in the database does not delete it. In that case the admin could see old data until the copy expires.
- **Profile only.** The response does not include the student's group, subject enrollments, or the admin who created the account. Those are available through other functions.