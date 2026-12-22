<a id="top"></a>

# Create password reset request / Создать запрос на сброс пароля

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Create password reset request (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** send a password reset link to a user. The user opens the link and chooses a new password. The admin never sees or sets the password.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

The link can be sent to students, teachers, and directors. It can't be sent to system admins, including the admin making the request.

| User status | Can a link be sent? |
|---|---|
| Active | Yes |
| Inactive | Yes |
| Graduated, expelled, or withdrawn | Yes |
| Pending activation | No. The account has not been activated yet |

## Input

| Information | Required? |
|---|---|
| ID of the user | Yes |

The ID must be a whole number from 1 to 2147483647.

## Success flow

1. The system checks that the user exists and has already activated their account.
2. The system creates a personal, single-use reset link. It expires after a configurable number of minutes defined in the system settings.
3. If the user already had a reset link, the new one replaces it, and the old one stops working.
4. A password reset email is prepared and placed in the email queue. It says that an administrator requested the reset, contains the link, and shows how long the link is valid.
5. The system records which admin triggered the email.
6. The admin receives a confirmation that the request was accepted, with no further data.

Saving the link and queuing the email happen together. If either fails, nothing is saved.

Sending the link does not change the user's password, status, or current login. The current password keeps working until the user sets a new one.

## Email delivery

The email isn't sent at the moment the admin makes the request. It waits in a queue, and a background process sends it shortly afterward. System admins can view the status of sent and failed emails and retry failed emails. If the link never arrives or has expired, the admin can make a new request.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| Logged in, but not as a system admin | Refused (access denied) |
| The user ID is not a whole number or is outside the allowed range | Refused, with a message saying which field is wrong |
| No user has this ID, or the ID belongs to a system admin | Refused (user not found) |
| The user is pending activation | Refused (a custom error is returned) |
| The admin has sent more than 5 requests in one minute | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown |

In every refused case, no reset link or email is created, and any existing link stays unchanged.

## Rules to be aware of

- A user has only one reset link at a time. The newest one wins.
- A reset link is also cancelled when the user's email address or password is changed.
- If the email address is being changed at the same moment, the two actions are handled one after the other. A link sent to the old address does not remain usable after the change.
- Each admin is limited to 5 requests per minute. A request counts once it passes the login, role, and input checks, even if it then fails (for example, user not found). The limit is per admin.

## Limitations and trade-offs

- **Reset link visible in the queued email.** The link is stored inside the queued email. Anyone who can view that email's content in the system could use the link to set the user's password before the user does. This is accepted as a limitation of the learning project, because the email must contain the link.
- **The expiry time starts at the request, not at delivery.** If the email is delayed or retried late, the link may already have expired or been replaced.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Создать запрос на сброс пароля (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** отправить пользователю ссылку для сброса пароля. Пользователь переходит по ссылке и сам задаёт новый пароль. Администратор не видит и не устанавливает пароль.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Ссылку можно отправить ученикам, учителям и директорам. Системным администраторам её отправить нельзя, в том числе самому себе.

| Статус пользователя | Можно отправить ссылку? |
|---|---|
| Активен | Да |
| Неактивен | Да |
| Выпустился, отчислен или выбыл | Да |
| Ожидает активации | Нет. Аккаунт ещё не активирован |

## Входные данные

| Информация | Обязательно? |
|---|---|
| ID пользователя | Да |

ID должен быть целым числом от 1 до 2147483647.

## Успешный сценарий

1. Система проверяет, что пользователь существует и уже активировал аккаунт.
2. Система создаёт персональную одноразовую ссылку для сброса пароля. Срок её действия истекает через заданное в настройках системы количество минут.
3. Если у пользователя уже была ссылка сброса, новая заменяет её, и старая перестаёт работать.
4. Письмо для сброса пароля готовится и ставится в очередь отправки. В нём сказано, что сброс запросил администратор, есть ссылка и указан срок её действия.
5. Система запоминает, по действию какого администратора создано письмо.
6. Администратор получает подтверждение, что запрос принят, без каких-либо дополнительных данных.

Сохранение ссылки и постановка письма в очередь выполняются как единое целое. Если что-то одно не удаётся, ничего не сохраняется.

Отправка ссылки не меняет пароль, статус и текущий вход пользователя. Старый пароль продолжает работать, пока пользователь не задаст новый.

## Отправка письма

Письмо не отправляется непосредственно в момент запроса. Сначала оно помещается в очередь, после чего фоновый процесс отправляет его через некоторое время. Системные администраторы могут просматривать статус отправленных и неотправленных писем, а также повторно отправлять письма, отправка которых завершилась ошибкой. Если ссылка так и не пришла или уже истекла, администратор может создать новый запрос.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (требуется авторизация) |
| Пользователь вошёл, но не как системный администратор | Отказ (доступ запрещён) |
| ID не является целым числом или выходит за допустимые границы | Отказ с сообщением о том, какое поле заполнено неверно |
| Пользователя с таким ID нет, либо это системный администратор | Отказ (пользователь не найден) |
| Пользователь ожидает активации | Отказ (возвращается соответствующая ошибка) |
| Администратор отправил более 5 запросов за одну минуту | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности не показываются |

Во всех случаях отказа ссылка и письмо не создаются, а уже существующая ссылка не меняется.

## Правила, о которых стоит знать

- У пользователя может быть только одна ссылка сброса одновременно. Действует самая новая.
- Ссылка сброса также отменяется при смене электронной почты или пароля пользователя.
- Если в тот же момент меняется электронная почта, оба действия выполняются по очереди. Ссылка, отправленная на старый адрес, не остаётся действующей после смены.
- Каждый администратор ограничен 5 запросами в минуту. Запрос учитывается, если он прошёл проверки входа, роли и введённых данных, даже если затем завершился ошибкой (например, пользователь не найден). Ограничение действует для каждого администратора отдельно.

## Ограничения

- **Ссылка сброса видна в письме из очереди.** Ссылка хранится внутри письма, стоящего в очереди. Тот, кто может просматривать содержимое этого письма в системе, может воспользоваться ссылкой и задать пароль раньше самого пользователя. Это принято как ограничение учебного проекта, потому что письмо обязательно должно содержать ссылку.
- **Срок действия отсчитывается с момента запроса, а не доставки.** Если письмо задержалось или было отправлено повторно с опозданием, ссылка к этому времени может уже истечь или быть заменена.

[Back to top / Наверх](#top)