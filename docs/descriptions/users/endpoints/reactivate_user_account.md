<a id="top"></a>

# Reactivate user account / Повторная активация аккаунта пользователя

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Reactivate user account (English)
x
[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** make a user's account active again, so the user can use the system. A notification saying the account was reactivated is sent to the user's email address.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

This function works on students, teachers, and directors. It can't be used on system admin accounts, including the admin's own. For this function those accounts are treated as if they don't exist.

The target user's status decides what happens:

| Current status | Can be reactivated? |
|---|---|
| Inactive | Yes |
| Graduated | Yes |
| Withdrawn | Yes |
| Expelled | Yes |
| Active | No, the account is already active |
| Pending activation | No, the user has to activate the account first |

## Input

The admin only chooses the user, by the user ID in the request address. No other data is needed.

## Success flow

1. The system finds the user and checks that the status allows reactivation.
2. The status is changed to active and saved. Nothing else about the account changes, including the role and password.
3. The saved (cached) detailed profile views of this user that system admins see are cleared, so the next time they are requested they show the new status. If the cache is unavailable, the reactivation still works.
4. A notification email is sent to the user in the background, so the admin doesn't wait.

Steps 3 and 4 happen only after the status is saved. If saving fails, nothing is changed and no email is sent. A successful reactivation returns no content.

## Logins

Reactivation doesn't restore or end any logins. A user who was deactivated has to log in again, with the same password.

## Email delivery

The notification is sent directly in the background and **does not** go through the email queue.

- It does not appear in the system admin's email list.
- It is not retried. If sending fails, the failure is logged, and the account stays active.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The admin's own account is inactive | Refused (account is inactive) |
| The user doesn't exist, or is a system admin | Refused (user not found) |
| The account is already active | Refused (user is already active) |
| The account is pending activation | Refused (account is pending activation) |
| The user ID in the address is not a whole number from 1 to 2147483647 | Refused, with a message about the ID |
| The admin has sent too many requests too quickly (more than 5 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem while saving | A general error. Nothing is changed, and no technical details are shown |

In every refused case, nothing is changed and no email is sent.

## Rules to be aware of

- Each admin is limited to 5 reactivation requests per minute. Requests refused because the user was not found or has the wrong status also count. Requests refused earlier (not logged in, not a system admin, an inactive admin account, or an invalid ID) do not.
- If two admins reactivate the same user at the same moment, only one succeeds. The other is told the user is already active, and only one email is sent.
- The system logs which admin reactivated which user.

## Limitations and trade-offs

- **The previous status is not kept.** A graduated, withdrawn, or expelled user becomes simply active. This also applies if such a user was deactivated first: reactivation does not bring the earlier status back. This is intended.
- **An old profile view may remain.** If clearing the cache fails, admins may see the previous status until the saved view expires. The failure is logged.
- **The email can be lost.** There is no record of it apart from the logs, and no way to resend it. If the application stops before sending finishes, the user is not notified.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Повторная активация аккаунта пользователя (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** снова сделать аккаунт пользователя активным, чтобы пользователь мог работать в системе. На адрес электронной почты пользователя отправляется уведомление о том, что аккаунт снова активен.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Функция работает с учениками, учителями и директорами. Аккаунты системных администраторов она менять не может, в том числе аккаунт самого администратора. Для этой функции такие аккаунты считаются несуществующими.

Результат зависит от текущего статуса пользователя:

| Текущий статус | Можно активировать повторно? |
|---|---|
| Неактивен | Да |
| Выпускник | Да |
| Выбыл | Да |
| Отчислен | Да |
| Активен | Нет, аккаунт уже активен |
| Ожидает активации | Нет, сначала пользователь должен активировать аккаунт |

## Входные данные

Администратор только выбирает пользователя: его ID указывается в адресе запроса. Других данных не требуется.

## Успешный сценарий

1. Система находит пользователя и проверяет, что его статус допускает повторную активацию.
2. Статус меняется на «активен» и сохраняется. Больше ничего в аккаунте не меняется, включая роль и пароль.
3. Сохранённые в кэше подробные представления профиля этого пользователя, которые видят системные администраторы, удаляются, поэтому при следующем запросе показывается новый статус. Если кэш недоступен, активация всё равно проходит.
4. Уведомление отправляется пользователю в фоне, поэтому администратору ждать не нужно.

Шаги 3 и 4 выполняются только после сохранения статуса. Если сохранить не удалось, не изменится ничего и письмо не будет отправлено. В ответ на успешный запрос ничего не возвращается.

## Вход в систему

Повторная активация не восстанавливает и не завершает входы в систему. Пользователю, которого деактивировали, нужно войти заново с прежним паролем.

## Отправка письма

Уведомление отправляется напрямую в фоне и **не проходит** через очередь писем.

- Оно не отображается в списке писем системного администратора.
- Повторных попыток отправки нет. Если отправить не удалось, сбой записывается в журнал, а аккаунт остаётся активным.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (действие не разрешено) |
| Аккаунт самого администратора неактивен | Отказ (аккаунт неактивен) |
| Такого пользователя нет, либо это системный администратор | Отказ (пользователь не найден) |
| Аккаунт уже активен | Отказ (пользователь уже активен) |
| Аккаунт ожидает активации | Отказ (аккаунт ожидает активации) |
| ID пользователя в адресе запроса не является целым числом от 1 до 2147483647 | Отказ с сообщением об ошибке в ID |
| Администратор отправил слишком много запросов за короткое время (более 5 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема при сохранении | Общая ошибка. Ничего не меняется, технические подробности не показываются |

Во всех случаях отказа данные не меняются и письмо не отправляется.

## Правила, о которых стоит знать

- Каждый администратор ограничен 5 запросами на повторную активацию в минуту. Запросы, отклонённые из-за того, что пользователь не найден или имеет неподходящий статус, тоже считаются. Запросы, отклонённые раньше (нет входа в систему, не системный администратор, неактивный аккаунт администратора или неверный ID), не считаются.
- Если два администратора одновременно активируют одного пользователя, успешным будет только один запрос. Второй получит ответ, что пользователь уже активен, а письмо будет отправлено один раз.
- Система записывает в журнал, какой администратор активировал какого пользователя.

## Ограничения

- **Прежний статус не сохраняется.** Выпускник, выбывший или отчисленный пользователь становится просто активным. Это касается и случая, когда такого пользователя сначала деактивировали: повторная активация не возвращает прежний статус. Это осознанное решение.
- **Может остаться старое представление профиля.** Если очистить кэш не удалось, администраторы могут видеть прежний статус, пока не истечёт срок хранения. Сбой записывается в журнал.
- **Письмо может потеряться.** Кроме записей в журнале, следов отправки нет, и отправить письмо повторно нельзя. Если приложение остановится до завершения отправки, пользователь не получит уведомление.

[Back to top / Наверх](#top)