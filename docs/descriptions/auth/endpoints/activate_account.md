<a id="top"></a>

# Activate account / Активировать аккаунт

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Activate account (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a new user turn on their account and set their own password, using the activation link sent to their email.

## Who can use it

Anyone who has a valid activation link. No login is needed. The account must be **pending activation**.

## Input

| Information | Required? |
|---|---|
| Activation token (taken from the activation link) | Yes |
| New password | Yes |
| New password again (confirmation) | Yes |

The system checks this information before changing anything:

- The new password must meet the system's password rules (strength and length).
- Both password fields must match.
- No other fields are accepted.

## Success flow

1. The system finds the account that the activation link belongs to, and checks that the link has not expired and the account is still pending activation.
2. The new password is saved in protected (hashed) form. The password itself is never stored.
3. The account status changes to **active**.
4. The activation link is removed, so it can't be used again.
5. The saved copy of this user's details that admins see is cleared, so admins see the new status.
6. An email confirming the activation is sent to the user.

The new password, the new status and the removal of the link are saved together. If saving fails, none of them change.

The response contains no data. The user is not logged in automatically and needs to log in with their email or phone number and the new password.

## Email delivery

The confirmation email is sent in the background, after the activation has been saved. The activation does not depend on it: if the email fails, the account stays active.

## Expired or lost links

The link expires after a configurable number of hours defined in the system settings. A system admin can send a new activation email while the account is still pending activation. The new link replaces the old one, which stops working.

## Failure cases

| Situation | Result |
|---|---|
| Information is missing or badly formatted, the password is too weak, the passwords don't match, or an unexpected field is sent | Refused, with a message describing the problem |
| The link is unknown, already used, or replaced by a newer one | Refused (invalid activation token) |
| The link has expired | Refused (expired activation token) |
| The account is not pending activation | Refused (a custom error is returned) |
| More than 3 requests in one minute | Refused, and the person must wait before trying again |
| An unexpected system problem | A general error. No technical details are shown to the user |

In every refused case, the account is not changed and no confirmation email is sent.

## Rules to be aware of

- Each activation link works only once.
- Only accounts that are pending activation can be activated.
- Requests are limited to 3 per minute. Requests refused by the input checks don't count. Requests with a wrong or expired link do count.

## Limitations and trade-offs

- **Activation link visible in the queued email.** The link is stored inside the activation email. Anyone who can view that email's content in the system could use it to activate the account and set the password before its owner does. This is an accepted limitation of the learning project, because the email must contain the link.
- **Shared request limit.** Since the user is not logged in, people on the same network address may share the limit of 3 requests per minute.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Активировать аккаунт (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет новому пользователю активировать свой аккаунт и установить собственный пароль по ссылке активации, отправленной на его электронную почту.

## Кто может использовать

Любой, у кого есть действующая ссылка активации. Входить в систему не нужно. Аккаунт должен иметь статус **«ожидает активации/pending activation»**.

## Входные данные

| Информация | Обязательно? |
|---|---|
| Токен активации (берётся из ссылки активации) | Да |
| Новый пароль | Да |
| Новый пароль повторно (подтверждение) | Да |

Перед внесением изменений система проверяет введённые данные:

- Новый пароль должен соответствовать правилам системы для паролей (сложность и длина).
- Оба поля пароля должны совпадать.
- Другие поля не принимаются.

## Успешный сценарий

1. Система находит аккаунт, которому принадлежит ссылка активации, и проверяет, что срок действия ссылки не истёк, а аккаунт всё ещё ожидает активации.
2. Новый пароль сохраняется в защищённом (хешированном) виде. Сам пароль нигде не хранится.
3. Статус аккаунта меняется на **«активен/active»**.
4. Ссылка активации удаляется, поэтому использовать её повторно нельзя.
5. Сохранённая копия данных этого пользователя, которую видят администраторы, очищается, чтобы администраторы видели новый статус.
6. Пользователю отправляется письмо с подтверждением активации.

Новый пароль, новый статус и удаление ссылки сохраняются как единое целое. Если сохранение не удаётся, ничего из этого не меняется.

Ответ не содержит данных. Вход в систему не выполняется автоматически: пользователю нужно войти, указав электронную почту или номер телефона и новый пароль.

## Отправка письма

Письмо с подтверждением отправляется в фоновом режиме после сохранения активации. Активация от него не зависит: если письмо отправить не удалось, аккаунт остаётся активным.

## Просроченные или потерянные ссылки

Срок действия ссылки истекает через заданное количество часов, настроенное в системных параметрах. Пока аккаунт ожидает активации, системный администратор может отправить новое письмо активации. Новая ссылка заменяет старую, и старая перестаёт работать.

## Ошибки

| Ситуация | Результат |
|---|---|
| Данные отсутствуют или указаны в неверном формате, пароль слишком слабый, пароли не совпадают либо передано лишнее поле | Отказ с описанием проблемы |
| Ссылка неизвестна, уже использована или заменена новой | Отказ (недействительный токен активации) |
| Срок действия ссылки истёк | Отказ (истёкший токен активации) |
| Аккаунт не ожидает активации | Отказ (возвращается соответствующая ошибка) |
| Отправлено более 3 запросов за одну минуту | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Технические подробности пользователю не показываются |

Во всех случаях отказа аккаунт не изменяется и письмо с подтверждением не отправляется.

## Правила, о которых стоит знать

- Каждая ссылка активации действует только один раз.
- Активировать можно только аккаунты, ожидающие активации.
- Действует ограничение: 3 запроса в минуту. Запросы, отклонённые проверкой введённых данных, не учитываются. Запросы с неверной или просроченной ссылкой учитываются.

## Ограничения

- **Ссылка активации видна в письме из очереди.** Ссылка хранится внутри письма активации. Тот, кто может просматривать содержимое этого письма в системе, может активировать аккаунт и установить пароль раньше владельца. Это принятое ограничение учебного проекта, потому что письмо обязательно должно содержать ссылку.
- **Общий лимит запросов.** Поскольку пользователь не вошёл в систему, люди с одним сетевым адресом могут делить лимит в 3 запроса в минуту.

[Back to top / Наверх](#top)