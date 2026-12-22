<a id="top"></a>

# Login / Вход в систему

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Login (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a person who already has an account sign in with their email address and password. If the details are correct, the system returns an **access token**. The person's app sends this token with every later request to prove who they are.

## Who can use it

Anyone, including people who are not logged in yet. No token is needed to log in.

An account can sign in only if it has a password and is allowed to log in:

| Account status | Can log in? |
|---|---|
| Active | Yes |
| Graduated, expelled, or withdrawn (former students) | Yes |
| Pending activation (the person has not activated the account yet) | No |
| Inactive (deactivated by an admin) | No |

## Input

| Information | Required? |
|---|---|
| Email address (sent in the field named "username") | Yes |
| Password | Yes |

The details must be sent as a form, not as JSON.

- Extra spaces around the email and capital letters don't matter.
- A password longer than 72 bytes can never match. This is a limit of the password hashing method, and such a password is refused like any other wrong password.

## Success flow

1. The system finds the account by its email address and checks the password.
2. Just before signing the person in, the system checks the account once more. If the password was changed or the account was deactivated while the login was being checked, the login is refused.
3. The system saves the person's session record. If it is their first login, the record is created. Otherwise its version number is increased by one, so every token issued earlier stops working. The record also stores the person's IP address and browser details (User-Agent). The browser details are trimmed, shortened to the allowed length, and left empty if blank.
4. The system creates the access token. It contains the user, the role, the session, and the session version number. It expires after a configurable number of minutes defined in the system settings.
5. The person receives the token in the response, together with the token type ("bearer"). The token is not stored in a cookie. The person's app must send it in the `Authorization: Bearer` header.

Saving the session and creating the token happen together. If any part fails, nothing is saved.

## Failure cases

| Situation | Result |
|---|---|
| The email is not registered | Refused (invalid credentials) |
| The email is not a valid email address (for example, it has no "@" or is too long) | Refused (invalid credentials) |
| The password is wrong, or longer than 72 bytes | Refused (invalid credentials) |
| The account has no password yet | Refused (invalid credentials) |
| The account is pending activation or inactive | Refused (invalid credentials) |
| The password was changed, or the account was deactivated, while the login was being checked | Refused (invalid credentials) |
| The email or password is missing, or the details are not sent as a form | Refused, with a message saying which field is wrong |
| More than 5 requests were sent from the same IP address in one minute (failed logins also count) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown to the user |

In every refused case, no token is issued and the session record does not change. Tokens that were already issued keep working.

## Rules to be aware of

- **The same answer for every login failure.** The system gives one identical "invalid credentials" answer for a wrong email, a wrong password, and an account that cannot log in. This way, nobody can use the login form to find out which emails are registered. The real reason is written only to the server log.
- **No timing clue.** For an email that doesn't exist, the system still does the same password-checking work as for a real account. The response time therefore doesn't reveal which emails are registered.
- **Only the newest login works.** Each person has a single session record, so every new login signs out the previous one. Someone who logs in on a second device is signed out of the first.
- **Rate limit.** Each IP address is limited to 5 login requests per minute. A request counts once the email and password are present in the request, even if the login then fails. Requests refused because of missing or badly sent fields don't count. The limit is per IP address, so one address reaching it doesn't block the others.
- **Former students can log in.** Graduated, expelled, and withdrawn users keep access to their account. Only pending-activation and inactive accounts are refused.

## Limitations and trade-offs

- **The limit is per IP address, not per account.** People who share one network address, such as a whole school using one connection, share the 5 requests per minute. Several wrong attempts from that address can briefly stop everyone on it from logging in. In the other direction, the limit does not stop someone who sends requests from many addresses.
- **The limit is weaker when Redis is unavailable.** The request counts are normally kept in Redis. If Redis is down, each running copy of the application counts requests separately, so the real limit can be higher.
- **One device at a time.** Because a new login signs out the previous one, a person cannot stay signed in on two devices at once.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Вход в систему (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет человеку, у которого уже есть аккаунт, войти в систему по адресу электронной почты и паролю. Если данные верны, система возвращает **токен доступа**. Приложение пользователя отправляет этот токен с каждым последующим запросом, чтобы подтвердить, кто он.

## Кто может использовать

Любой человек, в том числе тот, кто ещё не вошёл в систему. Для входа токен не нужен.

Войти может только аккаунт, у которого есть пароль и которому разрешён вход:

| Статус аккаунта | Может войти? |
|---|---|
| Активен | Да |
| Выпустился, исключён или отчислен по собственному желанию (бывшие ученики) | Да |
| Ожидает активации/pending activation (человек ещё не активировал аккаунт) | Нет |
| Неактивен (деактивирован администратором) | Нет |

## Входные данные

| Информация | Обязательно? |
|---|---|
| Адрес электронной почты (передаётся в поле «username») | Да |
| Пароль | Да |

Данные нужно отправлять в виде формы, а не JSON.

- Лишние пробелы вокруг электронной почты и заглавные буквы не имеют значения.
- Пароль длиннее 72 байт никогда не подойдёт. Это ограничение метода хеширования паролей, и такой пароль отклоняется так же, как любой неверный пароль.

## Успешный сценарий

1. Система находит аккаунт по адресу электронной почты и проверяет пароль.
2. Непосредственно перед входом система проверяет аккаунт ещё раз. Если пока проверялся вход, пароль был изменён или аккаунт деактивирован, в входе будет отказано.
3. Система сохраняет запись сессии пользователя. При первом входе запись создаётся. В остальных случаях номер её версии увеличивается на единицу, поэтому все ранее выданные токены перестают работать. В записи также сохраняются IP-адрес пользователя и данные о его браузере (User-Agent). Данные о браузере обрезаются по пробелам, сокращаются до допустимой длины, а пустое значение остаётся пустым.
4. Система создаёт токен доступа. В нём указаны пользователь, роль, сессия и номер версии сессии. Срок действия токена истекает через заданное количество минут, настроенное в системных параметрах.
5. Пользователь получает токен в ответе вместе с типом токена («bearer»). Токен не сохраняется в cookie. Приложение пользователя должно передавать его в заголовке `Authorization: Bearer`.

Сохранение сессии и создание токена выполняются как единое целое. Если любой из шагов не удаётся, ничего не сохраняется.

## Ошибки

| Ситуация | Результат |
|---|---|
| Адрес электронной почты не зарегистрирован | Отказ (неверные учётные данные) |
| Адрес электронной почты имеет неверный формат (например, нет «@» или он слишком длинный) | Отказ (неверные учётные данные) |
| Пароль неверный или длиннее 72 байт | Отказ (неверные учётные данные) |
| У аккаунта ещё нет пароля | Отказ (неверные учётные данные) |
| Аккаунт ожидает активации или неактивен | Отказ (неверные учётные данные) |
| Пока проверялся вход, пароль был изменён или аккаунт деактивирован | Отказ (неверные учётные данные) |
| Электронная почта или пароль отсутствуют, либо данные отправлены не в виде формы | Отказ с сообщением о том, какое поле заполнено неверно |
| С одного IP-адреса отправлено более 5 запросов за одну минуту (неудачные попытки входа тоже учитываются) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности пользователю не показываются |

Во всех случаях отказа токен не выдаётся, а запись сессии не меняется. Ранее выданные токены продолжают работать.

## Правила, о которых стоит знать

- **Одинаковый ответ при любой ошибке входа.** Система даёт один и тот же ответ «неверные учётные данные» при неверной почте, неверном пароле и аккаунте, которому нельзя входить. Так никто не может с помощью формы входа узнать, какие адреса зарегистрированы. Настоящая причина записывается только в журнал сервера.
- **Нет подсказки по времени ответа.** Для несуществующей почты система выполняет ту же работу по проверке пароля, что и для настоящего аккаунта. Поэтому время ответа не показывает, какие адреса зарегистрированы.
- **Работает только последний вход.** У каждого человека одна запись сессии, поэтому каждый новый вход завершает предыдущий. Кто входит на втором устройстве, выходит из системы на первом.
- **Ограничение частоты запросов.** Для каждого IP-адреса действует лимит в 5 запросов на вход в минуту. Запрос учитывается, если в нём есть электронная почта и пароль, даже если вход затем завершился ошибкой. Запросы, отклонённые из-за отсутствующих или неверно отправленных полей, не учитываются. Ограничение действует для каждого IP-адреса отдельно, поэтому достижение лимита одним адресом не блокирует остальных.
- **Бывшие ученики могут входить.** Выпустившиеся, исключённые и отчисленные пользователи сохраняют доступ к аккаунту. Отказ получают только аккаунты в статусе «ожидает активации» и неактивные.

## Ограничения

- **Лимит действует для IP-адреса, а не для аккаунта.** Люди, которые используют один сетевой адрес (например, вся школа через одно подключение), делят между собой 5 запросов в минуту. Несколько неудачных попыток с этого адреса могут ненадолго не дать войти всем остальным. С другой стороны, лимит не останавливает того, кто отправляет запросы со многих адресов.
- **Без Redis ограничение слабее.** Счётчики запросов обычно хранятся в Redis. Если Redis недоступен, каждый запущенный экземпляр приложения считает запросы отдельно, поэтому фактический лимит может оказаться выше.
- **Только одно устройство одновременно.** Поскольку новый вход завершает предыдущий, человек не может оставаться в системе на двух устройствах сразу.

[Back to top / Наверх](#top)