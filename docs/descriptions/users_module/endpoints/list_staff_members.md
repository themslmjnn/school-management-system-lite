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

## Inpute

All of this is optional. Without any of it, the admin gets the first 10 staff members, newest first.

| Information | What it does |
|---|---|
| First name | Shows only staff whose first name contains this text |
| Last name | Shows only staff whose last name contains this text |
| Phone number | Shows only staff whose phone number contains this text |
| Email address | Shows only staff whose email contains this text |
| Sort by | Created date (default), first name, last name, or status |
| Order | Ascending or descending (default: descending) |
| Skip | How many results to skip, from 0 to 1,000 (default 0) |
| Limit | How many results to return, from 1 to 100 (default 10) |

The system checks this information before searching:

- Each text filter must be 3 to 20 characters long. A filter made only of spaces is refused.
- Capital letters don't matter. Extra spaces in names and email are collapsed, and spaces in a phone number are removed.
- Filters match any part of the value, not only the beginning. Characters like `%`, `_` and `/` are treated as ordinary characters, not as wildcards.
- When several filters are given, a person must match **all** of them.
- Staff with the same sort value are always ordered by their internal ID, in the same direction as the chosen order, so the order is stable between requests.
- Sorting by status is alphabetical by the status name.

## Success flow

A page of results with these details for each person:

- ID
- First name, last name, and middle name
- Role (director or teacher)
- Status

The page also reports:

- the total number of matching staff
- the skip and limit that were used
- whether more results exist after this page

Email, phone number, address, and password details are never included. Staff are listed whatever their status: active, inactive, or pending activation.

If nobody matches, the admin gets an empty list with a total of 0. This is not an error.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| A filter is too short, too long, or only spaces; the sort field or order is not one of the allowed values; skip or limit is outside its range | Refused, with a message saying which parameter is wrong |
| The admin has sent too many requests too quickly (more than 15 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. No technical details are shown to the user |

## Rules to be aware of

- Only directors and teachers are listed, and system admins and students are always excluded.
- No status filtering is applied, so inactive and pending-activation staff appear in the list.
- Each admin is limited to 15 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.
- This function has no side effects. It sends no emails and changes no data.

## Limitations and trade-offs

- **Paging depth is capped.** Skip can't exceed 1,000 and limit can't exceed 100, so paging reaches at most the first 1,100 results of a search. This is intentional for the project's small data size. To find a person beyond that, narrow the search with filters. On the last reachable page, "more results" can show as true even though the next page can't be requested.
- **The email filter can't be checked in the results.** Admins can filter by email, but the list doesn't show emails. To see a person's email, open their full profile.
- **System admins are not visible.** This list can't be used to view any system admin account.

[Back to top / Наверх](#list-staff-members--перечислить-сотрудников)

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
| Сортировать по | Дате создания (по умолчанию), имени, фамилии или статусу |
| Порядок | По возрастанию или по убыванию (по умолчанию: по убыванию) |
| Пропустить (skip) | Сколько результатов пропустить, от 0 до 1 000 (по умолчанию 0) |
| Количество (limit) | Сколько результатов вернуть, от 1 до 100 (по умолчанию 10) |

Перед поиском система проверяет эти данные:

- Каждый текстовый фильтр должен содержать от 3 до 20 символов. Фильтр, состоящий только из пробелов, отклоняется.
- Регистр букв не важен. Лишние пробелы в именах и email сворачиваются, а в номере телефона удаляются.
- Фильтры ищут совпадение в любой части значения, а не только в начале. Символы `%`, `_` и `/` воспринимаются как обычные символы, а не как шаблоны.
- Если указано несколько фильтров, сотрудник должен соответствовать **всем** сразу.
- Сотрудники с одинаковым значением сортировки всегда упорядочены по внутреннему ID в том же направлении, что и выбранный порядок, поэтому порядок остаётся стабильным между запросами.
- Сортировка по статусу выполняется по алфавиту, по названию статуса.

## Успешный сценарий

Страницу результатов, где для каждого человека указано:

- ID
- Имя, фамилия и отчество
- Роль (директор или учитель)
- Статус

Вместе со страницей возвращается:

- общее количество подходящих сотрудников
- использованные значения skip и limit
- признак того, есть ли ещё результаты после этой страницы

Email, номер телефона, адрес и данные о пароле никогда не возвращаются. Сотрудники показываются при любом статусе: активные, неактивные и ожидающие активации.

Если никто не подошёл, администратор получит пустой список с общим количеством 0. Это не ошибка.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (нет разрешения) |
| Фильтр слишком короткий, слишком длинный или состоит только из пробелов; поле или порядок сортировки не из допустимых; skip или limit вне допустимого диапазона | Отказ с сообщением о том, какой параметр неверен |
| Администратор отправил слишком много запросов слишком быстро (больше 15 в минуту) | Отказ, нужно подождать перед новой попыткой |
| Непредвиденная системная ошибка | Общая ошибка. Технические подробности пользователю не показываются |

## Правила, о которых стоит знать

- В списке только директора и учителя. Системные администраторы и ученики всегда исключены.
- Фильтрация по статусу не применяется, поэтому в списке есть неактивные сотрудники и сотрудники, ожидающие активации.
- Каждый администратор ограничен 15 запросами в минуту. Лимит действует на каждого администратора отдельно, поэтому исчерпание лимита одним администратором не блокирует остальных.
- У функции нет побочных эффектов. Она не отправляет письма и не изменяет данные.

## Ограничения

- **Глубина просмотра ограничена.** Skip не может превышать 1 000, а limit не может превышать 100, поэтому листание доходит максимум до первых 1 100 результатов поиска. Это сделано намеренно, учитывая небольшой объём данных проекта. Чтобы найти человека за этим пределом, нужно сузить поиск фильтрами. На последней доступной странице признак «есть ещё результаты» может быть истинным, хотя следующую страницу запросить нельзя.
- **Фильтр по email нельзя проверить по результатам.** Администратор может фильтровать по email, но в списке email не показывается. Чтобы увидеть email человека, нужно открыть его полный профиль.
- **Системные администраторы не видны.** Через этот список нельзя просмотреть аккаунт ни одного системного администратора.

[Back to top / Наверх](#list-staff-members--перечислить-сотрудников)