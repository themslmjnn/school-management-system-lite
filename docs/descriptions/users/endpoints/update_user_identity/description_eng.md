# Update User Identity

## What it does

Lets a **system admin** correct a person's personal details: name, phone number, and home address. Only the details the admin sends are changed. Everything else stays as it was. The person is notified by email that an administrator changed their details.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

This function works on students, teachers, and directors. It can't be used on system admin accounts, including the admin's own. For this function those accounts are treated as if they don't exist.

The target user can be in any status (pending activation, active, inactive, graduated, withdrawn, or expelled). The status doesn't matter.

## What the admin provides

The admin sends only the fields they want to change. None of them is required, and at least one is needed for anything to happen.

| Information | Can be changed? | Can be cleared? |
|---|---|---|
| First name | Yes | No |
| Last name | Yes | No |
| Middle name | Yes | Yes |
| Phone number | Yes | No |
| Home address | Yes | Yes |

A field the admin doesn't send is left alone. A field that can be cleared is removed when the admin sends it as empty. A blank value also clears it.

Email, role, date of birth, status, and password can't be changed with this function. Sending any of them is refused. Email has its own change flow.

The system checks the new values before saving anything:

- Names must be 2 to 30 characters of English letters, up to three words. A word may contain one hyphen or apostrophe between letters. Capitalization is fixed automatically (for example, "anna-maria" becomes "Anna-Maria").
- The phone number must start with "+" and have 8 to 15 digits. Single spaces between digits are allowed and are removed when saved.
- The address must be 15 to 150 characters and must not contain control characters. Extra spaces are tidied up.

## What happens when it works

1. The new values are compared with the current ones. Only values that are actually different are saved.
2. The change is saved. A successful update returns no content.
3. The user's saved (cached) profile views are cleared, so the next time they are requested they show the new data. If the cache is unavailable, the update still works.
4. A notification email is sent to the user's current email address, whatever the user's status. It is sent in the background and doesn't make the admin wait.

All saved changes happen together. If saving fails, nothing is changed.

## When nothing changes

If the admin sends no fields, or sends values equal to the current ones, the request still succeeds. In that case nothing is saved, no cache is cleared, and no email is sent.

## Email delivery

This email is a simple "fire and forget" notification. It is not placed in the email queue and doesn't appear in the system admin's email list. If sending fails, the failure is only written to the application log. It is not retried and an admin can't retry it from the email list.

## When it doesn't work

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The user doesn't exist, or is a system admin | Refused (user not found) |
| A value is badly formatted, a field that can't be cleared is sent as empty, or an unknown field (such as email or role) is sent | Refused, with a message saying which field is wrong |
| The user ID in the address is not a whole number from 1 to 2147483647 | Refused, with a message about the ID |
| The new phone number already belongs to another user | Refused (phone number already taken) |
| The admin has sent too many requests too quickly (more than 7 in one minute, including requests that fail) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown |

In every refused case, nothing is changed and no email is sent.

## Rules to be aware of

- Phone numbers must be unique across all users, whatever their role, including system admins.
- Each admin is limited to 7 requests per minute. Every request counts, including ones that end in an error. The limit is per admin, so one admin reaching it doesn't block the others.
- The notification email goes to the user's current email, even if the account is not active yet.

## Known limitations

- **The notification email can be lost.** It has no queue, no retry, and no record of delivery. A failure is visible only in the logs. This was a deliberate decision, because the email is informational.
- **No history of what changed.** The system logs that an admin changed a user's details, but it doesn't store the old and new values.
- **Simultaneous edits.** If two admins change the same field of the same user at the same moment, the last save wins. Changes to different fields don't overwrite each other.
- **System admin accounts can't be edited** with this function.