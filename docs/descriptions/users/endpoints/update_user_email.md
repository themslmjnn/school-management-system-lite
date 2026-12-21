<a id="top"></a>

# Update user email / Изменение электронной почты пользователя

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Update user email (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** replace a user's email address directly, without any confirmation from the user. The user's current login stops working immediately, any pending links are cancelled, and a notification is sent to the **old** email address saying that an administrator changed the address. The notification contains the new address.

This is the admin override. A user changing their own email goes through a separate flow, with a confirmation link.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

This function works on students, teachers, and directors. It can't be used on system admin accounts, including the admin's own. For this function those accounts are treated as if they don't exist.

The target user can be in any status (pending activation, active, inactive, graduated, withdrawn, or expelled). The status doesn't matter.

## Input

The admin sends one field, the new email address. It is required.

The system checks and cleans the value before saving anything:

- It can be at most 50 characters long, counting any surrounding spaces.
- Surrounding spaces are removed, and the address is converted to lowercase.
- It must contain exactly one "@" and use English characters only.
- Before the "@", only English letters, digits, "_", "." and "-" are allowed. A dot or hyphen can't be first, last, or repeated next to another one.
- After the "@", a domain such as "school.edu" is required.

Any other field in the request is refused.

## Success flow

1. The new address is compared with the current one. If they are the same, the request ends here (see "When nothing changes").
2. The new address is saved, and the user's current login is invalidated. They must log in again.
3. The user's pending email change request, password reset link, and activation link are cancelled.
4. A notification email is placed in the email queue, addressed to the user's old address.
5. The saved (cached) profile views of this user are cleared, so the next time they are requested they show the new address. If the cache is unavailable, the update still works.

Steps 2 to 4 happen together. If saving fails, nothing is changed, no links are cancelled, and no email is queued. A successful update returns no content.

## When nothing changes

If the admin sends the user's current address (in any letter case), the request still succeeds. In that case nothing is saved, the login is not invalidated, no links are cancelled, no cache is cleared, and no email is queued.

## Email delivery

The notification goes through the normal email queue. It is sent in the background by the email worker, so the admin doesn't wait. It appears in the system admin's email list, and an admin can retry it from there if it fails.

- It is sent to the **old** address only. The owner of the old address is the one who must be warned if the change was not expected.
- Nothing is sent to the new address.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| The admin's own account has been deactivated | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The user doesn't exist, or is a system admin | Refused (user not found) |
| The new email already belongs to another user | Refused (email already taken) |
| The email is badly formatted or too long, or an unknown field is sent | Refused, with a message saying which field is wrong |
| The user ID in the address is not a whole number from 1 to 2147483647 | Refused, with a message about the ID |
| The admin has sent too many requests too quickly (more than 7 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown |

In every refused case, nothing is changed and no email is queued.

## Rules to be aware of

- Emails must be unique across all users, whatever their role or status, including system admins and accounts still pending activation.
- Each admin is limited to 7 requests per minute. Successful requests count, including those that change nothing, and so do "user not found" and "email already taken". Requests refused because of login, role, or invalid input don't count.
- The user's login is invalidated even if they are not currently logged in.
- Changes to the same user are processed one at a time. If two admins send different addresses at the same moment, the second one is applied after the first, and its notification goes to the address the first one set.

## Limitations and trade-offs

- **Users pending activation.** Their activation link is cancelled and no new one is sent automatically. They can't activate until an admin uses "resend activation email". This is intended.
- **Cancelled links are not replaced.** A user who was resetting their password, or changing their own email, has to start again.
- **Cached profile.** If clearing the cache fails, the old address may still be shown until the cached copy expires.
- **No dedicated history.** The system logs that an admin changed a user's email, but the log doesn't store the old and new addresses. The queued notification (old address as recipient, new address in the body) is the only record.
- **System admin accounts can't be edited** with this function.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Изменение электронной почты пользователя (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** напрямую заменить адрес электронной почты пользователя, без подтверждения со стороны пользователя. Текущий вход пользователя в систему сразу перестаёт действовать, ожидающие ссылки отменяются, а на **старый** адрес отправляется уведомление о том, что администратор изменил почту. В уведомлении указан новый адрес.

Это принудительная замена администратором. Когда пользователь меняет почту сам, используется отдельная процедура со ссылкой подтверждения.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Функция работает с учениками, учителями и директорами. Аккаунты системных администраторов она менять не может, в том числе аккаунт самого администратора. Для этой функции такие аккаунты считаются несуществующими.

Статус пользователя не важен: изменить почту можно у любого (ожидает активации, активен, неактивен, выпускник, выбыл или отчислен).

## Входные данные

Администратор присылает одно поле: новый адрес электронной почты. Оно обязательно.

Перед сохранением система проверяет и приводит значение в порядок:

- Длина не больше 50 символов с учётом пробелов по краям.
- Пробелы по краям убираются, адрес переводится в нижний регистр.
- Должен быть ровно один символ «@», только английские символы.
- До «@» допускаются английские буквы, цифры, «_», «.» и «-». Точка или дефис не могут стоять первыми, последними или повторяться подряд.
- После «@» нужен домен, например «school.edu».

Любое другое поле в запросе будет отклонено.

## Успешный сценарий

1. Новый адрес сравнивается с текущим. Если они совпадают, запрос на этом завершается (см. «Если менять нечего»).
2. Новый адрес сохраняется, текущий вход пользователя аннулируется. Ему нужно войти заново.
3. Ожидающий запрос на смену почты, ссылка сброса пароля и ссылка активации пользователя отменяются.
4. Уведомление ставится в очередь писем и адресуется на старый адрес пользователя.
5. Сохранённые в кэше представления профиля этого пользователя удаляются, поэтому при следующем запросе показывается новый адрес. Если кэш недоступен, изменение всё равно проходит.

Шаги 2–4 выполняются вместе. Если сохранить не удалось, не изменится ничего, ссылки не отменятся и письмо не будет поставлено в очередь. В ответ на успешный запрос ничего не возвращается.

## Если менять нечего

Если администратор прислал текущий адрес пользователя (в любом регистре), запрос всё равно считается успешным. При этом ничего не сохраняется, вход не аннулируется, ссылки не отменяются, кэш не очищается и письмо в очередь не ставится.

## Отправка письма

Уведомление проходит через обычную очередь писем. Его отправляет в фоне обработчик писем, поэтому администратору ждать не нужно. Письмо отображается в списке писем системного администратора, и при сбое администратор может повторить отправку оттуда.

- Письмо уходит только на **старый** адрес. Владелец старого адреса должен узнать об изменении, если оно было неожиданным.
- На новый адрес ничего не отправляется.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Аккаунт самого администратора деактивирован | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (действие не разрешено) |
| Такого пользователя нет, либо это системный администратор | Отказ (пользователь не найден) |
| Новый адрес уже принадлежит другому пользователю | Отказ (адрес электронной почты уже занят) |
| Адрес в неверном формате или слишком длинный, либо прислано неизвестное поле | Отказ с сообщением о том, какое поле указано неверно |
| ID пользователя в адресе запроса не является целым числом от 1 до 2147483647 | Отказ с сообщением об ошибке в ID |
| Администратор отправил слишком много запросов за короткое время (более 7 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности не показываются |

Во всех случаях отказа данные не меняются и письмо в очередь не ставится.

## Правила, о которых стоит знать

- Адрес электронной почты должен быть уникальным среди всех пользователей независимо от роли и статуса, включая системных администраторов и аккаунты, ожидающие активации.
- Каждый администратор ограничен 7 запросами в минуту. Считаются успешные запросы, в том числе ничего не меняющие, а также отказы «пользователь не найден» и «адрес уже занят». Отказы из-за входа, роли или неверных входных данных не считаются.
- Вход пользователя аннулируется, даже если он сейчас не в системе.
- Изменения одного и того же пользователя выполняются по очереди. Если два администратора одновременно отправят разные адреса, второй применится после первого, а его уведомление уйдёт на адрес, установленный первым.

## Ограничения

- **Пользователи, ожидающие активации.** Их ссылка активации отменяется, а новая автоматически не отправляется. Они не смогут активировать аккаунт, пока администратор не отправит письмо активации повторно. Так задумано.
- **Отменённые ссылки не заменяются.** Пользователю, который сбрасывал пароль или менял свою почту, придётся начать заново.
- **Профиль в кэше.** Если очистить кэш не удалось, старый адрес может показываться, пока не истечёт срок кэшированной копии.
- **Нет отдельной истории изменений.** Система записывает в журнал сам факт изменения почты администратором, но не хранит старый и новый адреса. Единственная запись об этом — поставленное в очередь уведомление (старый адрес в получателе, новый в тексте).
- **Аккаунты системных администраторов** этой функцией изменить нельзя.

[Back to top / Наверх](#top)