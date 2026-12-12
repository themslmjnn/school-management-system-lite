# Create User

## What it does

Lets a **system admin** register a new person in the school system. The person can be a student, a teacher, or a director. The account starts as unusable until the person activates it and sets their own password.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

System admin accounts can't be created this way. This function only creates students, teachers, and directors.

## What the admin provides

| Information | Required? |
|---|---|
| First name | Yes |
| Last name | Yes |
| Middle name | No |
| Role (student, teacher, or director) | Yes |
| Date of birth | Yes |
| Phone number | Yes |
| Email address | Yes |
| Home address | No |

The system checks this information before saving anything:

- Names, phone number, email, and address must be in an acceptable format and within length limits.
- The date of birth must be reasonable for the chosen role. Students and staff have different age requirements.
- Emails and phone numbers are tidied up automatically (extra spaces and capital letters don't matter).

## What happens when it works

1. The new user is saved with the status **Pending activation**. They have no password and can't log in yet.
2. The system records which admin created the account.
3. The system creates a personal, single-use activation link for the new user. The link expires after a set number of hours, which is configured in the system settings.
4. An activation email is prepared and placed in the email queue. The email welcomes the user, shows the email address on their account, and contains the activation link.
5. The admin receives the new user's details. The details never include a password.

All of this happens together. If any part fails, nothing is saved, so there are no half-created accounts.

## Email delivery

The email isn't sent at the moment the admin creates the user. It waits in a queue, and a background process sends it shortly afterward. System admins can see the status of sent and failed emails and retry failed ones. If the new user never receives the email, an admin can also send a new activation email from his own account.

## When it doesn't work

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| Required information is missing, badly formatted, or the role is "system admin" | Refused, with a message saying which field is wrong |
| The phone number already belongs to another user | Refused (phone number already taken) |
| The email already belongs to another user | Refused (email already taken) |
| The admin has sent too many requests too quickly (more than 7 in one minute, including requests that fail, such as a duplicate phone number or email) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown to the user |

In every refused case, no user, activation record, or email is created.

## Rules to be aware of

- Phone numbers and emails must be unique across all users, whatever their role.
- A new account always starts as "Pending activation," whatever the role.
- Each admin is limited to 7 requests per minute. Every request counts, including ones that end in an error. The limit is per admin, so one admin reaching it doesn't block the others.

## Known limitations

- **Activation link visible in the queued email.** The activation link is stored inside the queued email. Anyone who can view that email's content in the system could use the link to activate the account before its owner does. This was a deliberate design decision for the learning project, because the email must contain the link, and it is accepted as a limitation.
- **System admins can't be created through the API or any scripts.** This function cannot create a system admin account, and there is currently no other way to create one, whether through the API or through any script.