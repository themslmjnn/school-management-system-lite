<a id="top"></a>

# Confirm email change / Подтверждение смены электронной почты

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Confirm email change (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Finishes an email change that the user asked for earlier. The user opens the confirmation link sent to the **new** address, and the account's email address is replaced with it.

This is the second of two steps. Creating the request is a separate function. When a system admin changes a user's email, that is a separate flow with no confirmation.

## Who can use it

Anyone who has a valid confirmation link. No login is needed: the secret code in the link identifies the user.

It works for system admins, directors, teachers, and students, including graduated, withdrawn, and expelled students. It is refused for deactivated accounts and accounts that are pending activation.

## Input

One field, `email_change_token`: the secret code from the link. It is required and must be text. Any other field in the request is refused.

## Success flow

1. The system finds the pending request that matches the secret code, and locks it so it can't be confirmed twice at once.
2. It checks that the account is allowed to confirm and that the link hasn't expired.
3. The account's email address is replaced with the new one.
4. The pending email change is removed, together with any pending password reset or account activation.
5. Access tokens issued before the change stop working.
6. Saved copies (cache) of the user's profile are cleared.
7. A notification is sent to the **old** address.

Steps 3 to 5 happen together. If saving fails, none of them takes effect. A successful confirmation is answered with no content.

## Sign-in after the change

The new address is now the account's email. Access tokens issued earlier are refused. The function doesn't end the login session itself.

## Email delivery

A notification that the address was changed is sent to the **old** address. It shows both the old and the new address, and asks the owner to contact the school administrator if they didn't request the change.

It is sent in the background, so the user doesn't wait. It doesn't go through the email queue. If delivery fails, the email change still stands.

## Failure cases

| Situation | Result |
|---|---|
| The code is unknown, already used, replaced by a newer request, or cancelled | Refused (invalid email change token) |
| The account is deactivated or pending activation | Refused (invalid email change token) |
| The link has expired | Refused (expired email change token) |
| Another account has taken the new address in the meantime | Refused (email already taken) |
| The code is missing or not text, or an unknown field is sent | Refused, with a message saying which field is wrong |
| More than 3 requests in one minute from the same network address | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is changed, and no technical details are shown |

In every refused case, nothing is changed and no notification is sent.

## Rules to be aware of

- Each link works only once.
- A new request replaces the old one, so only the newest link works.
- If a system admin changes the user's email, the pending request is cancelled.
- Confirming cancels any pending password reset, so a reset link sent to the old address stops working.
- The limit is 3 requests per minute for each network address. Invalid and expired links count. Requests refused because of invalid input don't.

## Limitations and trade-offs

- **The link alone is enough.** Anyone who has it can confirm the change while it is valid.
- **The old address is told only afterwards.** The notification has no option to undo the change.
- **The notification isn't retried from the email list.** An admin can't resend it there if it fails.
- **A refused request stays.** After "email already taken", the pending request remains and gives the same answer until it expires or is replaced.
- **Expired requests aren't removed** by this function.
- **Login sessions aren't ended.** Only earlier access tokens stop working.
- **A saved profile may be out of date.** If the cache can't be cleared, the old address may be shown until the cached copy expires.
- **A shared network shares the limit.** Users behind the same network address count together.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Подтверждение смены электронной почты (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Завершает смену адреса электронной почты, которую пользователь запросил ранее. Пользователь открывает ссылку подтверждения, отправленную на **новый** адрес, и адрес аккаунта заменяется на него.

Это второй из двух шагов. Создание запроса — отдельная функция. Изменение почты системным администратором — это отдельная процедура без подтверждения.

## Кто может использовать

Любой, у кого есть действующая ссылка подтверждения. Вход в систему не нужен: пользователь определяется по секретному коду из ссылки.

Функция работает для системных администраторов, директоров, учителей и учеников, включая выпускников, выбывших и отчисленных. Для деактивированных аккаунтов и аккаунтов, ожидающих активации, будет отказ.

## Входные данные

Одно поле, `email_change_token`: секретный код из ссылки. Оно обязательно и должно быть текстом. Любое другое поле в запросе будет отклонено.

## Успешный сценарий

1. Система находит ожидающий запрос по секретному коду и блокирует его, чтобы его нельзя было подтвердить дважды одновременно.
2. Проверяется, что аккаунту разрешено подтверждение и что ссылка не истекла.
3. Адрес электронной почты аккаунта заменяется на новый.
4. Удаляется ожидающий запрос на смену почты, а также ожидающие сброс пароля и активация аккаунта, если они есть.
5. Токены доступа, выданные до смены, перестают работать.
6. Очищаются сохранённые копии (кеш) профиля пользователя.
7. На **старый** адрес отправляется уведомление.

Шаги 3–5 выполняются вместе. Если сохранить не удалось, ни один из них не вступит в силу. На успешное подтверждение приходит ответ без содержимого.

## Вход после смены

Теперь новый адрес является почтой аккаунта. Выданные ранее токены доступа отклоняются. Сам сеанс входа эта функция не завершает.

## Отправка письма

Уведомление о смене адреса отправляется на **старый** адрес. В нём указаны старый и новый адреса и есть просьба обратиться к администратору школы, если владелец не запрашивал смену.

Письмо отправляется в фоне, поэтому пользователю ждать не нужно. Оно не проходит через очередь писем. Если доставить его не удалось, смена адреса всё равно остаётся в силе.

## Ошибки

| Ситуация | Результат |
|---|---|
| Код неизвестен, уже использован, заменён новым запросом или отменён | Отказ (недействительный токен смены почты) |
| Аккаунт деактивирован или ожидает активации | Отказ (недействительный токен смены почты) |
| Срок действия ссылки истёк | Отказ (срок действия токена смены почты истёк) |
| Новый адрес за это время занял другой аккаунт | Отказ (адрес электронной почты уже занят) |
| Код не указан или не является текстом, либо прислано неизвестное поле | Отказ с сообщением о том, какое поле указано неверно |
| Более 3 запросов за одну минуту с одного сетевого адреса | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Данные не меняются, технические подробности не показываются |

Во всех случаях отказа данные не меняются и уведомление не отправляется.

## Правила, о которых стоит знать

- Каждая ссылка срабатывает только один раз.
- Новый запрос заменяет старый, поэтому работает только самая новая ссылка.
- Если системный администратор меняет почту пользователя, ожидающий запрос отменяется.
- Подтверждение отменяет ожидающий сброс пароля, поэтому ссылка для сброса, отправленная на старый адрес, перестаёт работать.
- Ограничение: 3 запроса в минуту с одного сетевого адреса. Недействительные и истёкшие ссылки считаются. Отказы из-за неверных входных данных не считаются.

## Ограничения

- **Достаточно одной ссылки.** Любой, у кого она есть, может подтвердить смену, пока ссылка действует.
- **Старый адрес узнаёт о смене только после неё.** В уведомлении нет возможности отменить смену.
- **Уведомление нельзя отправить повторно из списка писем.** При сбое администратор не сможет переслать его оттуда.
- **Отклонённый запрос остаётся.** После ответа «адрес уже занят» ожидающий запрос сохраняется и даёт тот же ответ, пока не истечёт или не будет заменён.
- **Истёкшие запросы не удаляются** этой функцией.
- **Сеансы входа не завершаются.** Перестают работать только выданные ранее токены доступа.
- **Сохранённый профиль может быть устаревшим.** Если очистить кеш не удалось, старый адрес может показываться, пока не истечёт срок копии.
- **Ограничение общее для всей сети.** Пользователи с одним сетевым адресом считаются вместе.

[Back to top / Наверх](#top)