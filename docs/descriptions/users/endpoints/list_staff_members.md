<a id="top"></a>

# List staff members / Перечислить сотрудников

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# List staff members (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** view a page of the school's staff: all **directors and teachers**. The list can be filtered by name, phone number, or email, and sorted. It only reads data and changes nothing.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

The list never includes students. It also never includes system admins, so an admin can't see their own account or other admins' accounts here.

## Input

All of this is optional. Without any of it, the admin gets the first 10 staff members, newest first.

| Information | What it does |
|---|---|
| First name | Shows only staff whose first name contains this text |
| Last name | Shows only staff whose last name contains this text |
| Phone number | Shows only staff whose phone number contains this text |
| Email address | Shows only staff whose email contains this text |
| Sort by | Sorts by created date (default), first name, last name, or status |
| Order | Orders by ascending or descending (default) |
| Skip | How many results to skip, from 0 to 1,000 (default 0) |
| Limit | How many results to return, from 1 to 100 (default 10) |

The system checks this information before searching:

- First and last name filters must be 2 to 20 characters long; phone number and email filters must be 3 to 20. A filter made only of spaces is refused.
- Capital letters don't matter. Extra spaces in names and email are collapsed, and spaces in a phone number are removed.
- Filters match any part of the value, not only the beginning. Characters like `%`, `_` and `/` are treated as ordinary characters, not as wildcards.
- When several filters are given, a person must match **all** of them.
- A filter containing control characters, such as the null character, is refused.
- Staff with the same sort value are always ordered by their internal ID, in the same direction as the chosen order, so the order is stable between requests.
- Sorting by status is alphabetical by the status name.

## Output

A page of results with these details for each person:

- ID
- First name, last name, and middle name
- Role (director or teacher)
- Status

The page also reports:

- the total number of matching staff
- the skip and limit that were used
- whether a further page can be requested

Email, phone number, address, and password details are never included. Staff are listed whatever their status: active, inactive, or pending activation.

If nobody matches, the admin gets an empty list with a total of 0. This is not an error.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| Logged in, but not as a system admin | Refused (access denied) |
| A filter is too short/long, only spaces, or contains control characters; the sort field or order is not one of the allowed values; skip or limit is outside its range | Refused, with a message saying which parameter is wrong |
| The admin has sent too many requests too quickly (more than 15 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. No technical details are shown to the user |

## Rules to be aware of

- Only directors and teachers are listed, and system admins and students are always excluded.
- No status filtering is applied, so inactive and pending-activation staff appear in the list.
- Each admin is limited to 15 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.
- This function has no side effects. It sends no emails and changes no data.

## Limitations and trade-offs

- **Paging depth is capped.** Skip can't exceed 1,000 and limit can't exceed 100, so paging reaches at most the first 1,100 results of a search. This is intentional for the project's small data size. Once the next skip would exceed 1,000, "more results" shows false even if more matching staff exist; the total still shows the real count. To find a person beyond that, narrow the search with filters.
- **The email/phone number filter can't be checked in the results.** Admins can filter by email/phone number, but the list doesn't show emails/phone numbers. To see a person's email/phone number, open their full profile.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Перечислить сотрудников (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** просматривать страницу со списком сотрудников школы: всех **директоров и учителей**. Список можно фильтровать по имени, номеру телефона или email и сортировать. Функция только читает данные и ничего не изменяет.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и неавторизованным пользователям отказано в доступе.

В списке никогда не бывает учеников. Системных администраторов в нём тоже нет, поэтому администратор не видит здесь ни свой аккаунт, ни аккаунты других администраторов.

## Входные данные

Всё перечисленное необязательно. Если ничего не указано, администратор получит первых 10 сотрудников, сначала самых новых.

| Информация | Что делает |
|---|---|
| Имя | Показывает только сотрудников, у которых имя содержит этот текст |
| Фамилия | Показывает только сотрудников, у которых фамилия содержит этот текст |
| Номер телефона | Показывает только сотрудников, у которых номер телефона содержит этот текст |
| Email | Показывает только сотрудников, у которых email содержит этот текст |
| Сортировка (sort by) | Сортирует по дате создания (по умолчанию), имени, фамилии или статусу |
| Порядок (order) | Сортирует по возрастанию или убыванию (по умолчанию) |
| Пропустить (skip) | Сколько результатов пропустить, от 0 до 1 000 (по умолчанию 0) |
| Количество (limit) | Сколько результатов вернуть, от 1 до 100 (по умолчанию 10) |

Перед поиском система проверяет эти данные:

- Фильтры по имени и фамилии должны содержать от 2 до 20 символов, фильтры по номеру телефона и email: от 3 до 20. Фильтр, состоящий только из пробелов, отклоняется.
- Регистр букв не важен. Лишние пробелы в именах и email сворачиваются, а в номере телефона удаляются.
- Фильтры ищут совпадение в любой части значения, а не только в начале. Символы `%`, `_` и `/` воспринимаются как обычные символы, а не как шаблоны.
- Если указано несколько фильтров, сотрудник должен соответствовать **всем** сразу.
- Фильтр с управляющими символами (например, нулевым символом) отклоняется.
- Сотрудники с одинаковым значением сортировки всегда упорядочены по внутреннему ID в том же направлении, что и выбранный порядок, поэтому порядок остаётся стабильным между запросами.
- Сортировка по статусу выполняется по алфавиту, по названию статуса.

## Выходные данные

Страницу результатов, где для каждого человека указано:

- ID
- Имя, фамилия и отчество
- Роль (директор или учитель)
- Статус

Вместе со страницей возвращается:

- общее количество подходящих сотрудников
- использованные значения skip и limit
- признак того, можно ли запросить следующую страницу

Email, номер телефона, адрес и данные о пароле никогда не возвращаются. Сотрудники показываются при любом статусе: активные, неактивные и ожидающие активации.

Если никто не подошёл, администратор получит пустой список с общим количеством 0. Это не ошибка.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (не авторизован) |
| Пользователь вошёл, но не как системный администратор | Отказ (доступ запрещён) |
| Фильтр слишком короткий/длинный, состоит только из пробелов или содержит управляющие символы; поле или порядок сортировки не из допустимых; skip или limit вне допустимого диапазона | Отказ с сообщением о том, какой параметр неверен |
| Администратор отправил слишком много запросов слишком быстро (больше 15 в минуту) | Отказ, нужно подождать перед новой попыткой |
| Непредвиденная системная ошибка | Общая ошибка. Технические подробности пользователю не показываются |

## Правила, о которых стоит знать

- В списке только директора и учителя. Системные администраторы и ученики всегда исключены.
- Фильтрация по статусу не применяется, поэтому в списке есть неактивные сотрудники и сотрудники, ожидающие активации.
- Каждый администратор ограничен 15 запросами в минуту. Лимит действует на каждого администратора отдельно, поэтому исчерпание лимита одним администратором не блокирует остальных.
- У функции нет побочных эффектов. Она не отправляет письма и не изменяет данные.

## Ограничения

- **Глубина просмотра ограничена.** Skip не может превышать 1 000, а limit не может превышать 100, поэтому листание доходит максимум до первых 1 100 результатов поиска. Это сделано намеренно, учитывая небольшой объём данных проекта. Если следующее значение skip превысило бы 1 000, признак «есть ещё результаты» равен false, даже если подходящие сотрудники ещё есть; общее количество при этом остаётся настоящим. Чтобы найти человека за этим пределом, нужно сузить поиск фильтрами.
- **Фильтр по email/номер телефона нельзя проверить по результатам.** Администратор может фильтровать по email/номер телефона, но в списке email/номер телефона не показывается. Чтобы увидеть email/номер телефона человека, нужно открыть его полный профиль.

[Back to top / Наверх](#top)