# Create User / Создание пользователя

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Create User (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** register a new person in the school system. The person can be a student, a teacher, or a director. The account starts as unusable until the person activates it and sets their own password.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

System admin accounts can't be created this way. This function only creates students, teachers, and directors.

## What the admin provides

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
- The date of birth must be reasonable for the chosen role. Students and staff have different age requirements.
- Emails and phone numbers are tidied up automatically (extra spaces and capital letters don't matter).

## What happens when it works

1. The new user is saved with the status **Pending activation**. They have no password and can't log in yet.
2. The system records which admin created the account.
3. The system creates a personal, single-use activation link for the new user. The link expires after a set number of hours, which is configured in the system settings.
4. An activation email is prepared and placed in the email queue. The email welcomes the user, shows the email address on their account, and contains the activation link.
5. The admin receives the new user's details. The details never include a password.

All of this happens together. If any part fails, nothing is saved, so there are no half-created accounts.

## Email delivery

The email isn't sent at the moment the admin creates the user. It waits in a queue, and a background process sends it shortly afterward. System admins can see the status of sent and failed emails and retry failed ones. If the new user never receives the email, an admin can also send a new activation email from their account.

## When it doesn't work

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| Required information is missing, badly formatted, or the role is "system admin" | Refused, with a message saying which field is wrong |
| The phone number already belongs to another user | Refused (phone number already taken) |
| The email already belongs to another user | Refused (email already taken) |
| The admin has sent too many requests too quickly (more than 7 in one minute, including requests that fail, such as a duplicate phone number or email) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is saved, and no technical details are shown to the user |

In every refused case, no user, activation record, or email is created.

## Rules to be aware of

- Phone numbers and emails must be unique across all users, whatever their role.
- A new account always starts as "Pending activation," whatever the role.
- Each admin is limited to 7 requests per minute. Every request counts, including ones that end in an error. The limit is per admin, so one admin reaching it doesn't block the others.

## Known limitations

- **Activation link visible in the queued email.** The activation link is stored inside the queued email. Anyone who can view that email's content in the system could use the link to activate the account before its owner does. This was a deliberate design decision for the learning project, because the email must contain the link, and it is accepted as a limitation.
- **The program cannot create system admins through the API or scripts.** The system has no built-in ability to create a system admin account, whether through the API or through any script. This function only creates students, teachers, and directors, and there is currently no other way to create a system admin.

[Back to top / Наверх](#create-user--создание-пользователя)

---

<a id="russian"></a>

# Создание пользователя (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает эта функция

Позволяет **системному администратору** зарегистрировать нового человека в школьной системе. Это может быть ученик, учитель или директор. Пока человек не активирует аккаунт и не задаст собственный пароль, пользоваться аккаунтом он не может.

## Кто может ею пользоваться

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Аккаунты системных администраторов таким способом создать нельзя. Функция создаёт только учеников, учителей и директоров.

## Что вводит администратор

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
- Дата рождения должна соответствовать выбранной роли. Для учеников и сотрудников действуют разные требования к возрасту.
- Электронная почта и номер телефона приводятся в порядок автоматически (лишние пробелы и заглавные буквы не имеют значения).

## Что происходит при успешном создании

1. Новый пользователь сохраняется со статусом **«Ожидает активации»**. Пароля у него нет, войти в систему он пока не может.
2. Система запоминает, какой администратор создал аккаунт.
3. Система создаёт для нового пользователя персональную одноразовую ссылку активации. Срок её действия ограничен определённым числом часов, которое задаётся в настройках системы.
4. Письмо с активацией готовится и ставится в очередь отправки. В письме есть приветствие, электронная почта аккаунта и ссылка активации.
5. Администратор получает данные нового пользователя. Пароль в них никогда не входит.

Всё это выполняется как единое целое. Если любой из шагов не удаётся, ничего не сохраняется, поэтому наполовину созданных аккаунтов не бывает.

## Отправка письма

Письмо отправляется не в тот момент, когда администратор создаёт пользователя. Оно ждёт в очереди, а фоновый процесс отправляет его чуть позже. Системные администраторы могут смотреть статус отправленных и неудавшихся писем и повторно отправлять неудавшиеся. Если новый пользователь так и не получил письмо, администратор также может отправить новое письмо с активацией из аккаунта этого пользователя.

## Когда создание не удаётся

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (действие не разрешено) |
| Обязательные данные отсутствуют, указаны в неверном формате, либо выбрана роль «системный администратор» | Отказ с сообщением о том, какое поле заполнено неверно |
| Номер телефона уже принадлежит другому пользователю | Отказ (номер телефона уже занят) |
| Электронная почта уже принадлежит другому пользователю | Отказ (электронная почта уже занята) |
| Администратор отправил слишком много запросов за короткое время (более 7 за одну минуту, включая запросы, завершившиеся ошибкой, например из-за дублирующегося телефона или электронной почты) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не сохраняется, технические подробности пользователю не показываются |

Во всех случаях отказа пользователь, запись активации и письмо не создаются.

## Правила, о которых стоит знать

- Номера телефонов и адреса электронной почты должны быть уникальными среди всех пользователей, независимо от роли.
- Новый аккаунт всегда начинается со статуса «Ожидает активации», независимо от роли.
- Каждый администратор ограничен 7 запросами в минуту. Считается каждый запрос, в том числе завершившийся ошибкой. Ограничение действует для каждого администратора отдельно, поэтому достижение лимита одним администратором не блокирует остальных.

## Известные ограничения

- **Ссылка активации видна в письме из очереди.** Ссылка активации хранится внутри письма, стоящего в очереди. Тот, кто может просматривать содержимое этого письма в системе, может воспользоваться ссылкой и активировать аккаунт раньше его владельца. Это осознанное проектное решение для учебного проекта, потому что письмо обязательно должно содержать ссылку. Это принято как ограничение.
- **Программа не умеет создавать системных администраторов через API или скрипты.** В системе нет встроенной возможности создать аккаунт системного администратора, ни через API, ни через какие-либо скрипты. Эта функция создаёт только учеников, учителей и директоров, и сейчас нет другого способа создать системного администратора.

[Back to top / Наверх](#create-user--создание-пользователя)