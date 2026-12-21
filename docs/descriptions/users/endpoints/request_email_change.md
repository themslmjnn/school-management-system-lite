<a id="top"></a>

# Request email change / Запрос на изменение электронной почты

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Request email change (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a signed-in user ask to change **their own** email address. A confirmation link is sent to the **new** address. The email address doesn't change until the user opens the link and confirms.

This function only creates the request. Confirming it is a separate step. When a system admin changes a user's email, that is a separate flow with no confirmation.

## Who can use it

Any signed-in user: system admins, directors, teachers, and students, including graduated, withdrawn, and expelled students. Deactivated users and anyone not logged in are refused.

A user can only request a change for their own account.

## Input

The user sends one field, the new email address. It is required. The current password is not asked for.

The system checks and cleans the value before saving anything:

- It can be at most 50 characters long, counting any surrounding spaces.
- Surrounding spaces are removed, and the address is converted to lowercase.
- It must contain exactly one "@" and use English characters only.
- Before the "@", only English letters, digits, "_", "." and "-" are allowed. A dot or hyphen can't be first, last, or repeated next to another one.
- After the "@", a domain such as "school.edu" is required.

Any other field in the request is refused.

## Success flow

1. The new address is compared with the current one. If they are the same, the request ends here (see "When nothing changes").
2. The system checks that no other account uses the new address.
3. A one-time confirmation link is created. Only a scrambled (hashed) form of its secret code is kept with the request.
4. The request is saved. If the user already has a pending request, it is replaced.
5. A confirmation email is placed in the email queue, addressed to the new address.

Steps 4 and 5 happen together. If saving fails, no request is saved or replaced, and no email is queued. A successful request is answered as "accepted", with no data.

The user stays logged in, and their email address stays the same.

## When nothing changes

If the user sends their current address (in any letter case), the request still succeeds. Nothing is saved and no email is queued. An earlier pending request, if there is one, is left as it is.

## Email delivery

The confirmation email goes through the normal email queue. It is sent in the background by the email worker, so the user doesn't wait. "Accepted" means the email was queued, not that it has arrived. It appears in the system admin's email list, and an admin can retry it from there if it fails.

- It is sent to the **new** address only. This proves that the user can read mail at that address.
- Nothing is sent to the current address.
- The link expires after a limited time (15 minutes by default, configurable from 1 to 60).

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| The user's account has been deactivated | Refused (access denied) |
| The new email already belongs to another user | Refused (email already taken) |
| The email is badly formatted, too long, or missing, or an unknown field is sent | Refused, with a message saying which field is wrong |
| The user has sent too many requests too quickly (more than 5 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown |

In every refused case, nothing is changed and no email is queued.

## Rules to be aware of

- A user has at most one pending email change request.
- A new request replaces the old one, so only the newest link works.
- Each user is limited to 5 requests per minute. Successful requests count, including those that change nothing, and so does "email already taken". Requests refused because of login or invalid input don't count.
- Anyone who has the link can confirm the change while it is valid. No login is needed.
- If a system admin changes the user's email, the pending request is cancelled.

## Limitations and trade-offs

- **The address is not reserved.** Several users can have a pending request for the same address. If another account takes it first, confirmation is refused.
- **Registered addresses can be discovered.** "Email already taken" tells a signed-in user that an address is in use. The request limit only slows this down.
- **No password check.** Someone using an open session can request a change to an address they control. This is intended.
- **No warning to the current address.** The owner is not told that a change was requested.
- **Sending the current address doesn't cancel.** An earlier pending request stays valid until it expires.
- **Old emails are still sent.** Replacing a request doesn't remove the earlier queued email, so the user may receive a link that no longer works. An email sent late may also arrive with an expired link.
- **The link is stored in the queued email.** The email's text, including the link, is kept in the database.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Запрос на изменение электронной почты (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет вошедшему в систему пользователю запросить смену **своего** адреса электронной почты. На **новый** адрес отправляется ссылка подтверждения. Адрес не меняется, пока пользователь не откроет ссылку и не подтвердит смену.

Эта функция только создаёт запрос. Подтверждение — отдельный шаг. Изменение почты системным администратором — это отдельная процедура без подтверждения.

## Кто может использовать

Любой вошедший в систему пользователь: системные администраторы, директора, учителя и ученики, включая выпускников, выбывших и отчисленных. Деактивированным пользователям и тем, кто не вошёл в систему, будет отказано.

Пользователь может запросить смену только для своего аккаунта.

## Входные данные

Пользователь присылает одно поле: новый адрес электронной почты. Оно обязательно. Текущий пароль не запрашивается.

Перед сохранением система проверяет и приводит значение в порядок:

- Длина не больше 50 символов с учётом пробелов по краям.
- Пробелы по краям убираются, адрес переводится в нижний регистр.
- Должен быть ровно один символ «@», только английские символы.
- До «@» допускаются английские буквы, цифры, «_», «.» и «-». Точка или дефис не могут стоять первыми, последними или повторяться подряд.
- После «@» нужен домен, например «school.edu».

Любое другое поле в запросе будет отклонено.

## Успешный сценарий

1. Новый адрес сравнивается с текущим. Если они совпадают, запрос на этом завершается (см. «Если менять нечего»).
2. Система проверяет, что новый адрес не занят другим аккаунтом.
3. Создаётся одноразовая ссылка подтверждения. Вместе с запросом хранится только зашифрованная (хешированная) форма её секретного кода.
4. Запрос сохраняется. Если у пользователя уже есть ожидающий запрос, он заменяется.
5. Письмо с подтверждением ставится в очередь и адресуется на новый адрес.

Шаги 4 и 5 выполняются вместе. Если сохранить не удалось, запрос не сохранится и не заменится, а письмо не будет поставлено в очередь. На успешный запрос приходит ответ «принято», без данных.

Пользователь остаётся в системе, а его адрес почты не меняется.

## Если менять нечего

Если пользователь прислал свой текущий адрес (в любом регистре), запрос всё равно считается успешным. Ничего не сохраняется, письмо в очередь не ставится. Ранее созданный ожидающий запрос, если он есть, остаётся без изменений.

## Отправка письма

Письмо с подтверждением проходит через обычную очередь писем. Его отправляет в фоне обработчик писем, поэтому пользователю ждать не нужно. Ответ «принято» означает, что письмо поставлено в очередь, а не что оно доставлено. Письмо отображается в списке писем системного администратора, и при сбое администратор может повторить отправку оттуда.

- Письмо уходит только на **новый** адрес. Так проверяется, что пользователь может читать почту на этом адресе.
- На текущий адрес ничего не отправляется.
- Ссылка действует ограниченное время (по умолчанию 15 минут, настраивается от 1 до 60).

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Аккаунт пользователя деактивирован | Отказ (доступ запрещён) |
| Новый адрес уже принадлежит другому пользователю | Отказ (адрес электронной почты уже занят) |
| Адрес в неверном формате, слишком длинный или не указан, либо прислано неизвестное поле | Отказ с сообщением о том, какое поле указано неверно |
| Пользователь отправил слишком много запросов за короткое время (более 5 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности не показываются |

Во всех случаях отказа данные не меняются и письмо в очередь не ставится.

## Правила, о которых стоит знать

- У пользователя может быть не более одного ожидающего запроса на смену почты.
- Новый запрос заменяет старый, поэтому работает только самая новая ссылка.
- Каждый пользователь ограничен 5 запросами в минуту. Считаются успешные запросы, в том числе ничего не меняющие, а также отказы «адрес уже занят». Отказы из-за входа или неверных входных данных не считаются.
- Любой, у кого есть ссылка, может подтвердить смену, пока она действует. Вход в систему не нужен.
- Если системный администратор меняет почту пользователя, ожидающий запрос отменяется.

## Ограничения

- **Адрес не резервируется.** Ожидающий запрос на один и тот же адрес могут иметь несколько пользователей. Если адрес раньше займёт другой аккаунт, в подтверждении будет отказано.
- **Можно узнать зарегистрированные адреса.** Ответ «адрес уже занят» сообщает вошедшему пользователю, что адрес используется. Ограничение числа запросов лишь замедляет такой перебор.
- **Пароль не проверяется.** Тот, кто пользуется открытым сеансом, может запросить смену на свой адрес. Так задумано.
- **Нет предупреждения на текущий адрес.** Владельцу не сообщают, что запрошена смена.
- **Отправка текущего адреса не отменяет запрос.** Ранее созданный ожидающий запрос действует, пока не истечёт.
- **Старые письма всё равно отправляются.** Замена запроса не удаляет прежнее письмо из очереди, поэтому пользователь может получить уже нерабочую ссылку. Письмо, отправленное с задержкой, тоже может прийти с истёкшей ссылкой.
- **Ссылка хранится в письме из очереди.** Текст письма вместе со ссылкой сохраняется в базе данных.

[Back to top / Наверх](#top)