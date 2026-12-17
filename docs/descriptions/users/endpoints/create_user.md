<a id="top"></a>

# Create user / Создать пользователя

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Create user (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** register a new person (user) in the school system. The person can be a student, a teacher, or a director. The account cannot be used until the person activates it and sets their own password.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

System admin accounts can't be created this way. This function only creates students, teachers, and directors.

## Input

| Information | Required? |
|---|---|
| First name | Yes |
| Last name | Yes |
| Middle name | No |
| Role (student, teacher, or director) | Yes |
| Date of birth | Yes |
| Phone number | Yes |
| Email address | Yes |
| Home address | No |

The system checks this information before saving anything:

- Names, phone number, email, and address must be in an acceptable format and within length limits.
- The date of birth must be reasonable for the chosen role. Students and staff (teachers/directors) have different age requirements.
- Emails and phone numbers are tidied up automatically (extra spaces and capital letters don't matter).

## Success flow

1. The new user is saved with the status **pending activation**. They have no password and can't log in yet.
2. The system records which admin created the account.
3. The system creates a personal, single-use activation link for the new user. The link expires after a configurable number of hours defined in the system settings.
4. An activation email is prepared and placed in the email queue. The email welcomes the user, shows the email address on their account, and contains the activation link.
5. The admin receives the new user's details. The details never include a password.

All of this happens together. If any part fails, nothing is saved, so there are no half-created accounts.

## Email delivery

The email isn't sent at the moment the admin creates the user. It waits in a queue, and a background process sends it shortly afterward. System admins can view the status of sent and failed emails and retry failed emails. If the new user never receives the email, a system admin can also send a new activation email through their admin account.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| Logged in, but not as a system admin | Refused (access denied) |
| Required information is missing or badly formatted, the role is "system admin", or an unexpected field is sent | Refused, with a message saying which field is wrong |
| The phone number already belongs to another user | Refused (a custom error is returned) |
| The email already belongs to another user | Refused (a custom error is returned) |
| The admin has sent more than 7 requests in one minute (requests that fail because of a duplicate phone number or email also count) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown to the user |

In every refused case, no user, activation record, or email is created.

## Rules to be aware of

- Phone numbers and emails must be unique across all users, whatever their role.
- A new account always starts as "pending activation," whatever the role.
- Each admin is limited to 7 requests per minute. A request counts once it passes the login, role, and input checks, even if it then fails (for example, a duplicate email). Requests refused by those checks don't count. The limit is per admin, so one admin reaching it doesn't block the others.

## Limitations and trade-offs

- **Activation link visible in the queued email.** The activation link is stored inside the queued email. Anyone who can view that email's content in the system could use the link to activate the account before its owner does. This was a deliberate design decision for the learning project, because the email must contain the link, and it is accepted as a limitation.
- **The program cannot create system admins through the API or scripts.** The system has no built-in ability to create a system admin account, whether through the API or through any script. This function only creates students, teachers, and directors, and there is currently no other way to create a system admin.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Создать пользователя (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** зарегистрировать нового человека (пользователя) в школьной системе. Это может быть ученик, учитель или директор. Аккаунт не может быть использован до его активации пользователем и установки пароля.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Аккаунты системных администраторов таким способом создать нельзя. Функция создаёт только учеников, учителей и директоров.

## Входные данные

| Информация | Обязательно? |
|---|---|
| Имя | Да |
| Фамилия | Да |
| Отчество | Нет |
| Роль (ученик, учитель или директор) | Да |
| Дата рождения | Да |
| Номер телефона | Да |
| Адрес электронной почты | Да |
| Домашний адрес | Нет |

Перед сохранением система проверяет введённые данные:

- Имена, номер телефона, электронная почта и адрес должны быть в допустимом формате и укладываться в ограничения по длине.
- Дата рождения должна соответствовать выбранной роли. Для учеников и сотрудников (учителей и директоров) установлены разные возрастные ограничения.
- Электронная почта и номер телефона приводятся в порядок автоматически (лишние пробелы и заглавные буквы не имеют значения).

## Успешный сценарий

1. Новый пользователь сохраняется со статусом **«ожидает активации/pending activation»**. Пароля у него нет, войти в систему он пока не может.
2. Система запоминает, какой администратор создал аккаунт.
3. Система создаёт персональную одноразовую ссылку для активации аккаунта нового пользователя. Срок действия ссылки истекает через заданное количество часов, настроенное в системных параметрах.
4. Письмо с активацией готовится и ставится в очередь отправки. В письме есть приветствие, электронная почта аккаунта и ссылка активации.
5. Администратор получает данные нового пользователя. Пароль в них не входит.

Всё это выполняется как единое целое. Если любой из шагов не удаётся, ничего не сохраняется, поэтому наполовину созданных аккаунтов не бывает.

## Отправка письма

Электронное письмо не отправляется непосредственно в момент создания пользователя администратором. Сначала оно помещается в очередь, после чего фоновый процесс отправляет его через некоторое время. Системные администраторы могут просматривать статус отправленных и неотправленных писем, а также повторно отправлять письма, отправка которых завершилась ошибкой. Если новый пользователь так и не получил письмо, системный администратор также может отправить новое письмо для активации аккаунта через свой административный аккаунт.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (требуется авторизация) |
| Пользователь вошёл, но не как системный администратор | Отказ (доступ запрещён) |
| Обязательные данные отсутствуют или указаны в неверном формате, выбрана роль «системный администратор» либо передано лишнее поле | Отказ с сообщением о том, какое поле заполнено неверно |
| Номер телефона уже принадлежит другому пользователю | Отказ (возвращается соответствующая ошибка) |
| Электронная почта уже принадлежит другому пользователю | Отказ (возвращается соответствующая ошибка) |
| Администратор отправил более 7 запросов за одну минуту (запросы, отклонённые из-за дублирующегося телефона или электронной почты, тоже учитываются) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности пользователю не показываются |

Во всех случаях отказа пользователь, запись активации и письмо не создаются.

## Правила, о которых стоит знать

- Номера телефонов и адреса электронной почты должны быть уникальными среди всех пользователей, независимо от роли.
- Новый аккаунт всегда начинается со статуса **«ожидает активации/pending activation»**, независимо от роли.
- Каждый администратор ограничен 7 запросами в минуту. Запрос учитывается, если он прошёл проверки входа, роли и введённых данных, даже если затем завершился ошибкой (например, из-за дублирующейся электронной почты). Запросы, отклонённые этими проверками, не учитываются. Ограничение действует для каждого администратора отдельно, поэтому достижение лимита одним администратором не блокирует остальных.

## Ограничения

- **Ссылка активации видна в письме из очереди.** Ссылка активации хранится внутри письма, стоящего в очереди. Тот, кто может просматривать содержимое этого письма в системе, может воспользоваться ссылкой и активировать аккаунт раньше его владельца. Это осознанное проектное решение для учебного проекта, потому что письмо обязательно должно содержать ссылку. Это принято как ограничение.
- **Программа не умеет создавать системных администраторов через API или скрипты.** В системе нет встроенной возможности создать аккаунт системного администратора, ни через API, ни через какие-либо скрипты. Эта функция создаёт только учеников, учителей и директоров, и сейчас нет другого способа создать системного администратора.

[Back to top / Наверх](#top)