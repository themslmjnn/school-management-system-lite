<a id="top"></a>

# List students / Перечислить учеников

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# List students (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** view a page of the school's students, whatever stage of school life they are at. The list can be filtered by name, phone number, or email, and sorted. It only reads data and changes nothing.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

The list contains students only. Directors, teachers, and system admins never appear in it.

## Input

All of this is optional. Without any of it, the admin gets the first 10 students, newest first.

| Information | What it does |
|---|---|
| First name | Shows only students whose first name contains this text |
| Last name | Shows only students whose last name contains this text |
| Phone number | Shows only students whose phone number contains this text |
| Email address | Shows only students whose email contains this text |
| Sort by | Sorts by created date (default), first name, last name, or status |
| Order | Orders by ascending or descending (default) |
| Skip | How many results to skip, from 0 to 1,000 (default 0) |
| Limit | How many results to return, from 1 to 100 (default 10) |

The system checks this information before searching:

- Each text filter must be 3 to 20 characters long. A filter made only of spaces is refused.
- Capital letters don't matter. Extra spaces in names and email are collapsed, and spaces in a phone number are removed.
- Filters match any part of the value, not only the beginning. Characters like `%`, `_` and `/` are treated as ordinary characters, not as wildcards.
- When several filters are given, a student must match **all** of them.
- Students with the same sort value are always ordered by their internal ID, in the same direction as the chosen order, so the order is stable between requests.
- Sorting by status is alphabetical by the status name, not by the order of a student's life at school.

## Outcome

A page of results with these details for each student:

- ID
- First name, last name, and middle name
- Status

The page also reports:

- the total number of matching students
- the skip and limit that were used
- whether more results exist after this page

Email, phone number, address, date of birth, role, and password details are never included. Students are listed whatever their status: active, inactive, pending activation, graduated, withdrawn, or expelled.

If nobody matches, the admin gets an empty list with a total of 0. This is not an error.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| Logged in, but not as a system admin | Refused (access denied) |
| A filter is too short/long, or only spaces; the sort field or order is not one of the allowed values; skip or limit is outside its range | Refused, with a message saying which parameter is wrong |
| The admin has sent too many requests too quickly (more than 15 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. No technical details are shown to the user |

## Rules to be aware of

- Only students are listed. Directors, teachers, and system admins are always excluded.
- No status filtering is applied, so former students (graduated, withdrawn, expelled) and students who have not yet activated their account appear alongside current ones.
- Each admin is limited to 15 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.
- This function has no side effects. It sends no emails and changes no data.

## Limitations and trade-offs

- **Paging depth is capped.** Skip can't exceed 1,000 and limit can't exceed 100, so paging reaches at most the first 1,100 results of a search. This is intentional for the project's small data size. To find a student beyond that, narrow the search with filters. On the last reachable page, "more results" can show as true even though the next page can't be requested.
- **Short names can't be searched.** A text filter needs at least 3 characters, so a student whose whole name has only 2 letters can't be found by that name alone. This is intentional, to prevent overly broad searches. Use another filter, or search by part of another field.
- **The email/phone number filter can't be checked in the results.** Admins can filter by email/phone number, but the list doesn't show emails/phone numbers. To see a student's email/phone number, open their full profile.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Перечислить учеников (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** просматривать постраничный список учеников школы, независимо от того, на каком этапе обучения они находятся. Список можно фильтровать по имени, фамилии, телефону и email, а также сортировать. Функция только читает данные и ничего не меняет.

## Кто может использовать

Только системные администраторы. Директорам, учителям, ученикам и неавторизованным пользователям доступ закрыт.

В списке есть только ученики. Директора, учителя и системные администраторы в него никогда не попадают.

## Входные данные

Все параметры необязательны. Если не указать ничего, администратор получит первых 10 учеников, начиная с самых новых.

| Параметр | Что делает |
|---|---|
| Имя | Оставляет только учеников, в имени которых встречается этот текст |
| Фамилия | Оставляет только учеников, в фамилии которых встречается этот текст |
| Номер телефона | Оставляет только учеников, в номере которых встречается этот текст |
| Email | Оставляет только учеников, в email которых встречается этот текст |
| Сортировка (sort by) | Сортирует по дате создания (по умолчанию), имени, фамилии или статусу |
| Порядок (order) | Сортирует по возрастанию или убыванию (по умолчанию) |
| Skip | Сколько результатов пропустить: от 0 до 1 000 (по умолчанию 0) |
| Limit | Сколько результатов вернуть: от 1 до 100 (по умолчанию 10) |

Перед поиском система проверяет параметры:

- Каждый текстовый фильтр должен содержать от 3 до 20 символов. Фильтр из одних пробелов отклоняется.
- Регистр не учитывается. В имени, фамилии и email повторяющиеся пробелы схлопываются в один, а в номере телефона все пробелы удаляются.
- Совпадение ищется в любой части значения, а не только в начале. Символы `%`, `_` и `/` считаются обычными символами и не работают как шаблоны.
- Если указано несколько фильтров, ученик должен подходить под **все** сразу.
- Ученики с одинаковым значением сортировки упорядочиваются по внутреннему ID в том же направлении, что и выбранный порядок, поэтому результат не «прыгает» между запросами.
- Сортировка по статусу идёт по алфавиту, по названию статуса, а не по очерёдности этапов обучения.

## Выходные данные

Страницу результатов. Для каждого ученика в ней указаны:

- ID
- имя, фамилия и отчество
- статус

Кроме списка, в ответе есть:

- общее число подходящих учеников
- применённые значения skip и limit
- признак того, есть ли результаты после этой страницы

Email, телефон, адрес, дата рождения, роль и данные о пароле в ответ не попадают. Ученики показываются при любом статусе: активные, неактивные, ожидающие активации, выпускники, отчисленные по собственному желанию (withdrawn) и исключённые (expelled).

Если подходящих учеников нет, администратор получает пустой список и общее число 0. Это не ошибка.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо срок входа истёк или токен недействителен | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (нет разрешения) |
| Фильтр слишком короткий/длинный или состоит из одних пробелов; поле или порядок сортировки не из разрешённых; skip или limit вне допустимого диапазона | Отказ с сообщением, какой параметр указан неверно |
| Администратор отправил слишком много запросов за короткое время (больше 15 в минуту) | Отказ, нужно подождать перед повторной попыткой |
| Непредвиденная ошибка системы | Общая ошибка без технических подробностей |

## Правила, о которых стоит знать

- В списке только ученики. Директора, учителя и системные администраторы исключены всегда.
- Фильтра по статусу нет, поэтому бывшие ученики (выпускники, отчисленные, исключённые) и те, кто ещё не активировал аккаунт, показываются вместе с действующими.
- Лимит составляет 15 запросов в минуту на одного администратора. Он считается отдельно для каждого, поэтому исчерпав его, один администратор не мешает остальным.
- У функции нет побочных эффектов: она не отправляет письма и ничего не изменяет.

## Ограничения

- **Глубина листания ограничена.** Skip не больше 1 000, limit не больше 100, поэтому через список можно дойти максимум до первых 1 100 результатов поиска. Это сделано намеренно: данных в проекте немного. Чтобы найти ученика дальше этой границы, сузьте поиск фильтрами. На последней доступной странице признак «есть ещё результаты» может быть истинным, хотя запросить следующую страницу уже нельзя.
- **Очень короткие имена найти по имени нельзя.** Текстовый фильтр принимает не меньше 3 символов, поэтому ученика, чьё имя или фамилия состоит из 2 букв, этим фильтром не найти. Так задумано, чтобы поиск не выдавал слишком много случайных совпадений. В таком случае используйте другой фильтр.
- **Фильтр по email/номер телефона нельзя проверить по выдаче.** Фильтровать по email/номер телефона можно, но в списке email/номер телефона не показывается. Чтобы увидеть email/номер телефона ученика, нужно открыть его полный профиль.

[Back to top / Наверх](#top)