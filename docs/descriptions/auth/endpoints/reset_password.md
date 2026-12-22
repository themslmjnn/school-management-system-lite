<a id="top"></a>

# Reset password / Сброс пароля

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Reset password (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a user who received a password reset link set a new password. This is the second step of password recovery: the link is first requested through "forgot password".

## Who can use it

Anyone who has a valid reset link. Logging in is not required, because the link itself proves who the request is for.

Users with the status **pending activation** can't use it. They set their first password by activating their account.

## Input

| Information | Required? |
|---|---|
| Reset token (taken from the link) | Yes |
| New password | Yes |
| New password again (confirmation) | Yes |

The system checks this information before changing anything:

- The new password must meet the system's strength and length requirements.
- Both password entries must match.
- The new password must be different from the current one.

## Success flow

1. The system finds the account that the reset link belongs to.
2. It confirms that the link has not expired and that the account is allowed to reset its password.
3. It confirms that the new password differs from the current one.
4. The new password is saved. Only a protected (hashed) form is stored, never the password itself.
5. The reset link is removed, so it can't be used again.
6. The user's existing logins stop working.
7. A "your password was changed" email is sent to the user.

The user is not logged in automatically. They log in with the new password.

Steps 4 to 6 happen together. If any of them fails, nothing changes and the link stays usable until it expires.

## Email delivery

The notification is sent in the background after the password has been saved. It doesn't go through the email queue, so system admins can't view or retry it. If sending fails, the password change still stands.

## Failure cases

| Situation | Result |
|---|---|
| Required information is missing, the password is too weak or too long, the two entries don't match, or an unexpected field is sent | Refused, with a validation error |
| The link is unknown, already used, or replaced by a newer one | Refused (invalid password reset token) |
| The link has expired | Refused (expired password reset token) |
| The account is pending activation | Refused (invalid password reset token) |
| The new password is the same as the current one | Refused (same password). The link stays usable |
| More than 3 requests in one minute | Refused, and the user must wait before trying again |
| An unexpected system problem | A general error. Nothing is changed, and no technical details are shown |

In every refused case, the password and existing logins stay as they were, and no email is sent.

## Rules to be aware of

- A reset link works only once and only for a limited time.
- Requesting a new link replaces the previous one.
- Confirming an email change cancels any pending reset link.
- Inactive, graduated, expelled, and withdrawn users can reset their password. Resetting it does not change their status, so an inactive user still can't log in.
- The limit is 3 requests per minute. Requests refused by the input checks don't count; other requests count even if they fail.

## Limitations and trade-offs

- **The link is enough to change the password.** Anyone who gets hold of a valid reset link can set a new password, so the short lifetime and single use are the main protections.
- **The notification is not tracked.** A failed "password changed" email is not visible to admins and can't be retried by them.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Сброс пароля (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет пользователю, получившему ссылку для сброса пароля, задать новый пароль. Это второй шаг восстановления пароля: сначала ссылка запрашивается через функцию «забыли пароль».

## Кто может использовать

Любой, у кого есть действующая ссылка для сброса. Входить в систему не нужно, потому что сама ссылка определяет, для кого выполняется запрос.

Пользователи со статусом **«ожидает активации/pending activation»** воспользоваться этой функцией не могут. Первый пароль они задают при активации аккаунта.

## Входные данные

| Информация | Обязательно? |
|---|---|
| Токен сброса (берётся из ссылки) | Да |
| Новый пароль | Да |
| Новый пароль повторно (подтверждение) | Да |

Перед изменением система проверяет введённые данные:

- Новый пароль должен соответствовать требованиям системы к надёжности и длине.
- Оба введённых пароля должны совпадать.
- Новый пароль должен отличаться от текущего.

## Успешный сценарий

1. Система находит аккаунт, которому принадлежит ссылка для сброса.
2. Проверяет, что срок действия ссылки не истёк и что этому аккаунту разрешено сбросить пароль.
3. Проверяет, что новый пароль отличается от текущего.
4. Новый пароль сохраняется. Хранится только его защищённая (хешированная) форма, но не сам пароль.
5. Ссылка для сброса удаляется, поэтому использовать её повторно нельзя.
6. Действующие входы пользователя в систему перестают работать.
7. Пользователю отправляется письмо о том, что пароль был изменён.

Автоматического входа не происходит. Пользователь входит в систему с новым паролем.

Шаги 4–6 выполняются как единое целое. Если любой из них не удаётся, ничего не меняется, а ссылкой можно пользоваться, пока не истечёт срок её действия.

## Отправка письма

Уведомление отправляется в фоне после сохранения пароля. Оно не проходит через очередь писем, поэтому системные администраторы не могут его увидеть или отправить повторно. Если отправка не удалась, изменённый пароль всё равно остаётся в силе.

## Ошибки

| Ситуация | Результат |
|---|---|
| Обязательные данные отсутствуют, пароль слишком слабый или слишком длинный, два пароля не совпадают либо передано лишнее поле | Отказ с ошибкой проверки данных |
| Ссылка неизвестна, уже использована или заменена более новой | Отказ (недействительный токен сброса пароля) |
| Срок действия ссылки истёк | Отказ (токен сброса пароля просрочен) |
| Аккаунт ожидает активации | Отказ (недействительный токен сброса пароля) |
| Новый пароль совпадает с текущим | Отказ (пароль совпадает с текущим). Ссылка остаётся действующей |
| Более 3 запросов за одну минуту | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не меняется, технические подробности не показываются |

Во всех случаях отказа пароль и действующие входы остаются прежними, а письмо не отправляется.

## Правила, о которых стоит знать

- Ссылка для сброса действует только один раз и только в течение ограниченного времени.
- Запрос новой ссылки заменяет предыдущую.
- Подтверждение смены электронной почты отменяет ожидающую ссылку для сброса.
- Неактивные, выпустившиеся, исключённые и отчисленные по собственному желанию пользователи могут сбросить пароль. Их статус при этом не меняется, поэтому неактивный пользователь всё равно не сможет войти.
- Ограничение составляет 3 запроса в минуту. Запросы, отклонённые проверкой введённых данных, не учитываются; остальные учитываются, даже если завершились ошибкой.

## Ограничения

- **Ссылки достаточно для смены пароля.** Тот, кто получит действующую ссылку для сброса, сможет задать новый пароль, поэтому основная защита — короткий срок действия и одноразовость.
- **Уведомление не отслеживается.** Если письмо об изменении пароля не отправилось, администраторы этого не увидят и не смогут отправить его повторно.

[Back to top / Наверх](#top)