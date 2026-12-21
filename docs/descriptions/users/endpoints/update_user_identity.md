<a id="top"></a>

# Update user identity / Изменение персональных данных пользователя

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Update user identity (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** update a person's personal details: name, phone number, and home address. Only the details the admin sends are changed. Everything else stays as it was. The person is notified by email that an administrator changed their details.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

This function works on students, teachers, and directors. It can't be used on system admin accounts, including the admin's own. For this function those accounts are treated as if they don't exist.

The target user can be in any status (pending activation, active, inactive, graduated, withdrawn, or expelled). The status doesn't matter.

## Input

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

- Names must be 2 to 30 characters long: up to three words of English letters, each with at least 2 letters. A word may contain one hyphen or apostrophe between letters. Extra spaces are tidied up and capitalization is fixed automatically (for example, "anna-maria" becomes "Anna-Maria").
- The phone number must start with "+" and have 8 to 15 digits, the first of which is not 0. Single spaces between digits are allowed and are removed when saved.
- The address must be 15 to 150 characters and must not contain control characters. Extra spaces are tidied up.

## Success flow

1. The new values are compared with the current ones. Only values that are actually different are saved.
2. The change is saved. A successful update returns no content.
3. The user's saved (cached) profile views are cleared, so the next time they are requested they show the new data. If the cache is unavailable, the update still works.
4. A notification email is sent to the user's current email address, whatever the user's status. It is sent in the background and doesn't make the admin wait.

All saved changes happen together. If saving fails, nothing is changed.

## When nothing changes

If the admin sends no fields, or sends values equal to the current ones, the request still succeeds. In that case nothing is saved, no cache is cleared, and no email is sent.
Values are compared after tidying, so a phone number that differs only by spaces counts as unchanged.

## Email delivery

This email is a simple "fire and forget" notification. It is not placed in the email queue and doesn't appear in the system admin's email list. If sending fails, the failure is only written to the application log. It is not retried and an admin can't retry it from the email list.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| The admin's own account is inactive | Refused (account is inactive) |
| Logged in, but not as a system admin | Refused (access denied) |
| The user doesn't exist, or is a system admin | Refused (user not found) |
| A value is badly formatted, a field that can't be cleared is sent as empty, or an unknown field (such as email or role) is sent | Refused, with a message saying which field is wrong |
| The user ID in the address is not a whole number from 1 to 2147483647 | Refused, with a message about the ID |
| The new phone number already belongs to another user | Refused (phone number already taken) |
| The admin has sent too many requests too quickly (more than 7 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown |

In every refused case, nothing is changed and no email is sent.

## Rules to be aware of

- Phone numbers must be unique across all users, whatever their role, including system admins.
- Each admin is limited to 7 requests per minute. Requests that succeed, change nothing, or end in "user not found", "phone number already taken" or an unexpected error all count. Requests refused for login, role or badly formatted input don't count. The limit is per admin, so one admin reaching it doesn't block the others.
- The notification email goes to the user's current email, even if the account is not active yet.

## Limitations and trade-offs

- **The notification email can be lost.** It has no queue, no retry, and no record of delivery. A failure is visible only in the logs. This was a deliberate decision, because the email is informational.
- **No history of what changed.** The system logs that an admin changed a user's details, but it doesn't store the old and new values.
- **Simultaneous edits.** If two admins change the same field of the same user at the same moment, the last save wins. Changes to different fields don't overwrite each other.
- **System admin accounts can't be edited** with this function.
- **Old data can stay visible for a while.** If clearing the cache fails, or a profile is read at the very moment of the update, the old details may be shown until the cached copy expires.
- **Intentional capitals are lost.** Name capitalization is rewritten, so "McDonald" is saved as "Mcdonald".

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Изменение персональных данных пользователя (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** исправить персональные данные человека: имя, номер телефона и домашний адрес. Меняются только те данные, которые администратор прислал, всё остальное остаётся как было. Пользователю отправляется письмо о том, что администратор изменил его данные.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Функция работает с учениками, учителями и директорами. Аккаунты системных администраторов она менять не может, в том числе аккаунт самого администратора. Для этой функции такие аккаунты считаются несуществующими.

Статус пользователя не важен: изменить данные можно у любого (ожидает активации, активен, неактивен, выпускник, отчислен и так далее).

## Входные данные

Администратор присылает только те поля, которые хочет изменить. Ни одно поле не обязательно, но чтобы что-то произошло, нужно прислать хотя бы одно.

| Данные | Можно изменить? | Можно очистить? |
|---|---|---|
| Имя | Да | Нет |
| Фамилия | Да | Нет |
| Отчество | Да | Да |
| Номер телефона | Да | Нет |
| Домашний адрес | Да | Да |

Поле, которое администратор не прислал, остаётся без изменений. Поля, которые можно очистить, очищаются, если прислать их пустыми или состоящими из одних пробелов.

Электронную почту, роль, дату рождения, статус и пароль этой функцией изменить нельзя, такой запрос будет отклонён. Для смены почты есть отдельная процедура.

Перед сохранением система проверяет новые значения:

- Имя, фамилия и отчество: от 2 до 30 символов, не больше трёх слов из английских букв, в каждом слове не меньше 2 букв. Внутри слова допускается один дефис или апостроф между буквами. Лишние пробелы убираются, а заглавные буквы расставляются автоматически (например, «anna-maria» станет «Anna-Maria»).
- Номер телефона начинается с «+» и содержит от 8 до 15 цифр, первая из которых не 0. Одиночные пробелы между цифрами допускаются, при сохранении они убираются.
- Адрес: от 15 до 150 символов, без управляющих символов. Лишние пробелы убираются.

## Успешный сценарий

1. Новые значения сравниваются с текущими. Сохраняются только те, которые действительно отличаются.
2. Изменения сохраняются. В ответ на успешный запрос ничего не возвращается.
3. Сохранённые в кэше представления профиля этого пользователя удаляются, поэтому при следующем запросе показываются новые данные. Если кэш недоступен, изменение всё равно проходит.
4. На текущую электронную почту пользователя отправляется уведомление, независимо от статуса пользователя. Письмо уходит в фоне, администратору ждать не нужно.

Все сохраняемые изменения применяются одновременно. Если сохранить не удалось, не изменится ничего.

## Если менять нечего

Если администратор не прислал ни одного поля или прислал значения, совпадающие с текущими, запрос всё равно считается успешным. При этом ничего не сохраняется, кэш не очищается и письмо не отправляется.
Значения сравниваются после приведения к единому виду, поэтому номер телефона, отличающийся только пробелами, считается прежним.

## Отправка письма

Это простое уведомление по принципу «отправил и забыл». Оно не попадает в очередь писем и не отображается в списке писем у системного администратора. Если отправка не удалась, ошибка лишь записывается в журнал приложения. Повторной попытки нет, и повторить отправку из списка писем администратор не может.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (требуется авторизация) |
| Аккаунт самого администратора неактивен | Отказ (аккаунт неактивен) |
| Пользователь вошёл, но не как системный администратор | Отказ (доступ запрещён) |
| Такого пользователя нет, либо это системный администратор | Отказ (пользователь не найден) |
| Значение в неверном формате, поле, которое нельзя очистить, прислано пустым, либо прислано неизвестное поле (например, email или role) | Отказ с сообщением о том, какое поле указано неверно |
| ID пользователя в адресе запроса не является целым числом от 1 до 2147483647 | Отказ с сообщением об ошибке в ID |
| Новый номер телефона уже принадлежит другому пользователю | Отказ (номер телефона уже занят) |
| Администратор отправил слишком много запросов за короткое время (более 7 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности не показываются |

Во всех случаях отказа данные не меняются и письмо не отправляется.

## Правила, о которых стоит знать

- Номер телефона должен быть уникальным среди всех пользователей независимо от роли, включая системных администраторов.
- Каждый администратор ограничен 7 запросами в минуту. Считаются успешные запросы, запросы без изменений, а также завершившиеся ошибкой «пользователь не найден», «номер телефона уже занят» или неожиданной ошибкой. Запросы, отклонённые из-за входа, роли или неверного формата данных, не считаются. Лимит действует на каждого администратора отдельно, поэтому достижение лимита одним администратором не блокирует других.
- Уведомление уходит на текущую почту пользователя, даже если аккаунт ещё не активирован.

## Ограничения

- **Уведомление может потеряться.** У него нет очереди, повторных попыток и записи о доставке, а сбой виден только в журналах. Это осознанное решение, так как письмо носит информационный характер.
- **Нет истории изменений.** Система записывает в журнал сам факт изменения данных администратором, но не хранит старые и новые значения.
- **Одновременное редактирование.** Если два администратора одновременно меняют одно и то же поле одного пользователя, сохранится последнее изменение. Изменения разных полей друг друга не затирают.
- **Аккаунты системных администраторов** этой функцией изменить нельзя.
- **Старые данные могут отображаться ещё некоторое время.** Если очистить кэш не удалось или профиль читают в момент изменения, старые данные могут показываться, пока не истечёт срок хранения копии в кэше.
- **Намеренные заглавные буквы теряются.** Регистр в именах переписывается, поэтому «McDonald» сохранится как «Mcdonald».

[Back to top / Наверх](#top)