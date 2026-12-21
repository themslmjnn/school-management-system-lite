<a id="top"></a>

# Deactivate user account / Деактивация аккаунта пользователя

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Deactivate user account (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** block a user's access to the system. The user's current login stops working immediately, the account becomes inactive, and a notification is sent to the user's email address saying that an administrator deactivated the account.

The account and its data are not deleted.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

This function works on students, teachers, and directors. It can't be used on system admin accounts, including the admin's own. For this function those accounts are treated as if they don't exist.

Whether the account can be deactivated depends on its status:

| Current status | Can be deactivated? |
|---|---|
| Active | Yes |
| Graduated | Yes (see "Limitations and trade-offs") |
| Expelled | Yes (see "Limitations and trade-offs") |
| Withdrawn | Yes (see "Limitations and trade-offs") |
| Inactive | No, it is already inactive |
| Pending activation | No |

## Input

The admin only chooses the user, by ID. There is nothing else to send.

## Success flow

1. The user is found, and the status is checked.
2. The account becomes inactive.
3. The user's current login is invalidated.
4. A notification email is placed in the email queue, addressed to the user.
5. The saved (cached) admin views of this user's profile are cleared, so the next time an admin requests the profile it shows the new status. If the cache is unavailable, the deactivation still works.

Steps 2 to 4 are saved together. If saving fails, nothing is changed and no email is queued. A successful deactivation returns no content.

## After deactivation

- The user can't use their old login, log in again, or reset their password while the account is inactive.
- Group assignments, subject enrollments, teaching assignments, and head of class assignments are not changed.
- The user's own cached profile view is deliberately left in place. They can't access it while inactive.

## Email delivery

The notification goes through the normal email queue. It is sent in the background by the email worker, so the admin doesn't wait. It appears in the system admin's email list, and an admin can retry it from there if it fails.

The subject is "Your SMS Lite account has been deactivated". The message says that the user can't access the account while it is deactivated, and to contact the school administrator if this was a mistake.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The user doesn't exist, or is a system admin | Refused (user not found) |
| The account is already inactive | Refused (user is already inactive) |
| The account is pending activation | Refused (account is pending activation) |
| The user ID in the address is not a whole number from 1 to 2147483647 | Refused, with a message about the ID |
| The admin has sent too many requests too quickly (more than 5 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem while saving | A general error. Nothing is saved, and no technical details are shown |

In every refused case, nothing is changed and no email is queued.

## Rules to be aware of

- Each admin is limited to 5 requests per minute. Requests that end in "user not found", "already inactive", or "pending activation" also count.
- The user's current login is invalidated even if they are not using the system at that moment. A user who has never logged in can be deactivated too.
- If two requests deactivate the same user at the same moment, only the first succeeds. The second is refused as already inactive, so only one email is queued.

## Limitations and trade-offs

- **The previous status is not stored.** A graduated, expelled, or withdrawn user can be deactivated, and that status is replaced with inactive. This was a deliberate decision.
- **Pending requests are not cancelled.** An email change request or a password reset link created earlier is not removed. It can't be used while the account is inactive.
- **Cache problems.** If the cache can't be cleared, admins may see the old status until the saved view expires.
- **No dedicated history.** The system logs which admin deactivated which user, and the queued email records the admin who triggered it. There is no separate history of status changes.
- **System admin accounts can't be deactivated** with this function.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Деактивация аккаунта пользователя (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** закрыть пользователю доступ к системе. Текущий вход пользователя сразу перестаёт действовать, аккаунт становится неактивным, а на адрес электронной почты пользователя отправляется уведомление о том, что администратор деактивировал аккаунт.

Аккаунт и его данные не удаляются.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Функция работает с учениками, учителями и директорами. Аккаунты системных администраторов она деактивировать не может, в том числе аккаунт самого администратора. Для этой функции такие аккаунты считаются несуществующими.

Возможность деактивации зависит от статуса аккаунта:

| Текущий статус | Можно деактивировать? |
|---|---|
| Активен | Да |
| Выпускник | Да (см. «Ограничения») |
| Отчислен | Да (см. «Ограничения») |
| Выбыл | Да (см. «Ограничения») |
| Неактивен | Нет, он уже неактивен |
| Ожидает активации | Нет |

## Входные данные

Администратор только указывает пользователя по ID. Больше ничего присылать не нужно.

## Успешный сценарий

1. Система находит пользователя и проверяет его статус.
2. Аккаунт становится неактивным.
3. Текущий вход пользователя аннулируется.
4. Уведомление ставится в очередь писем и адресуется пользователю.
5. Сохранённые в кэше административные представления профиля этого пользователя удаляются, поэтому при следующем запросе администратор увидит новый статус. Если кэш недоступен, деактивация всё равно проходит.

Шаги 2–4 сохраняются вместе. Если сохранить не удалось, не изменится ничего и письмо не будет поставлено в очередь. В ответ на успешный запрос ничего не возвращается.

## После деактивации

- Пока аккаунт неактивен, пользователь не может пользоваться старым входом, войти заново или сбросить пароль.
- Назначения в группы, записи на предметы, назначения преподавания и классного руководства не меняются.
- Кэш собственного профиля пользователя намеренно не удаляется. Пока аккаунт неактивен, пользователь не может его получить.

## Отправка письма

Уведомление проходит через обычную очередь писем. Его отправляет в фоне обработчик писем, поэтому администратору ждать не нужно. Письмо отображается в списке писем системного администратора, и при сбое администратор может повторить отправку оттуда.

Тема письма: «Your SMS Lite account has been deactivated». В письме сказано, что пока аккаунт деактивирован, доступа к нему нет, а если это ошибка, нужно обратиться к администратору школы.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (действие не разрешено) |
| Такого пользователя нет, либо это системный администратор | Отказ (пользователь не найден) |
| Аккаунт уже неактивен | Отказ (пользователь уже неактивен) |
| Аккаунт ожидает активации | Отказ (аккаунт ожидает активации) |
| ID пользователя в адресе запроса не является целым числом от 1 до 2147483647 | Отказ с сообщением об ошибке в ID |
| Администратор отправил слишком много запросов за короткое время (более 5 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема при сохранении | Общая ошибка. Ничего не сохраняется, технические подробности не показываются |

Во всех случаях отказа данные не меняются и письмо в очередь не ставится.

## Правила, о которых стоит знать

- Каждый администратор ограничен 5 запросами в минуту. Запросы, завершившиеся отказом «пользователь не найден», «уже неактивен» или «ожидает активации», тоже считаются.
- Текущий вход пользователя аннулируется, даже если в этот момент он не работает в системе. Пользователя, который ещё ни разу не входил, тоже можно деактивировать.
- Если два запроса одновременно деактивируют одного пользователя, успешным будет только первый. Второй получит отказ, так как аккаунт уже неактивен, поэтому в очередь попадёт только одно письмо.

## Ограничения

- **Прежний статус не сохраняется.** Выпускника, отчисленного или выбывшего пользователя можно деактивировать, и его статус заменяется на «неактивен». Это осознанное решение.
- **Ранее созданные запросы не отменяются.** Созданный ранее запрос на смену почты или ссылка сброса пароля не удаляются. Пока аккаунт неактивен, воспользоваться ими нельзя.
- **Проблемы с кэшем.** Если очистить кэш не удалось, администраторы могут видеть старый статус, пока не истечёт срок сохранённого представления.
- **Нет отдельной истории изменений.** Система записывает в журнал, какой администратор деактивировал какого пользователя, а в письме из очереди сохраняется администратор, вызвавший отправку. Отдельной истории смены статусов нет.
- **Аккаунты системных администраторов** этой функцией деактивировать нельзя.

[Back to top / Наверх](#top)