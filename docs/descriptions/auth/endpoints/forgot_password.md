<a id="top"></a>

# Forgot password / Забыли пароль

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Forgot password (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a person who has forgotten their password ask for a password reset link by email. Asking for a link doesn't change the password. The current password keeps working.

## Who can use it

Anyone, without logging in.

A link is sent only if the email belongs to an account that has already been activated. This includes inactive accounts and graduated, expelled and withdrawn users. Accounts that are **pending activation** get no link.

## Input

| Information | Required? |
|---|---|
| Email address | Yes |

Extra spaces and capital letters in the email don't matter.

## Success flow

1. The person enters their email address.
2. The system creates a personal reset link. The link expires after a configurable number of minutes defined in the system settings.
3. Any earlier reset link for the account stops working.
4. An email with the link and its lifetime is placed in the email queue.
5. The person receives a short "request accepted" response with no account details.

The reset link and the email are saved together. If any part fails, neither is saved.

## The response doesn't reveal accounts

The system gives the same "request accepted" response when:

- a link was queued;
- no account has that email;
- the account is pending activation.

This stops someone from using the response to find out which emails are registered.

## Email delivery

The email isn't sent at the moment of the request. It waits in a queue, and a background process sends it shortly afterward. System admins can view the status of sent and failed emails and retry failed emails.

## Failure cases

| Situation | Result |
|---|---|
| The email field is missing or isn't text, or an unexpected field is sent | Refused, with a message saying which field is wrong |
| More than 5 requests in one minute | Refused, and the person must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown |

## Rules to be aware of

- Only the newest reset link works.
- The limit is 5 requests per minute. Requests refused by the input check don't count.

## Limitations and trade-offs

- **Reset link visible in the queued email.** Anyone who can view the email's content in the system could use the link to set a new password before the account owner does.
- **No limit per account.** The request limit doesn't stop requests from several sources for the same email. These can fill the owner's mailbox, and each one cancels the previous link.
- **Response time may differ.** A request for an eligible account does more work, so careful timing could hint that the account exists.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Забыли пароль (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет человеку, забывшему пароль, запросить по электронной почте ссылку для его сброса. Сам запрос пароль не меняет. Текущий пароль продолжает действовать.

## Кто может использовать

Любой человек, без входа в систему.

Ссылка отправляется, только если электронная почта принадлежит уже активированному аккаунту. Это относится и к неактивным аккаунтам, а также к выпускникам, отчисленным и выбывшим пользователям. Для аккаунтов со статусом **«ожидает активации/pending activation»** ссылка не отправляется.

## Входные данные

| Информация | Обязательно? |
|---|---|
| Адрес электронной почты | Да |

Лишние пробелы и заглавные буквы в адресе не имеют значения.

## Успешный сценарий

1. Человек вводит адрес своей электронной почты.
2. Система создаёт персональную ссылку для сброса пароля. Срок действия ссылки истекает через заданное количество минут, настроенное в системных параметрах.
3. Любая прежняя ссылка сброса для этого аккаунта перестаёт действовать.
4. Письмо со ссылкой и сроком её действия ставится в очередь отправки.
5. Человек получает короткий ответ «запрос принят» без данных об аккаунте.

Ссылка сброса и письмо сохраняются вместе. Если любой из шагов не удаётся, не сохраняется ни то, ни другое.

## Ответ не раскрывает наличие аккаунта

Система даёт одинаковый ответ «запрос принят», когда:

- письмо со ссылкой поставлено в очередь;
- аккаунта с такой почтой нет;
- аккаунт ожидает активации.

Это не позволяет по ответу узнать, какие адреса зарегистрированы.

## Отправка письма

Письмо не отправляется непосредственно в момент запроса. Сначала оно помещается в очередь, после чего фоновый процесс отправляет его через некоторое время. Системные администраторы могут просматривать статус отправленных и неотправленных писем, а также повторно отправлять письма, отправка которых завершилась ошибкой.

## Ошибки

| Ситуация | Результат |
|---|---|
| Поле электронной почты отсутствует или не является текстом, либо передано лишнее поле | Отказ с сообщением о том, какое поле заполнено неверно |
| Более 5 запросов за одну минуту | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности не показываются |

## Правила, о которых стоит знать

- Действует только самая новая ссылка сброса.
- Ограничение составляет 5 запросов в минуту. Запросы, отклонённые проверкой введённых данных, не учитываются.

## Ограничения

- **Ссылка сброса видна в письме из очереди.** Тот, кто может просматривать содержимое письма в системе, может воспользоваться ссылкой и задать новый пароль раньше владельца аккаунта.
- **Нет ограничения на аккаунт.** Ограничение запросов не мешает отправлять их из нескольких источников для одного адреса. Это может переполнить почтовый ящик владельца, и каждый такой запрос отменяет предыдущую ссылку.
- **Время ответа может отличаться.** Запрос для подходящего аккаунта выполняет больше работы, поэтому по точным замерам времени можно предположить, что аккаунт существует.

[Back to top / Наверх](#top)