<a id="top"></a>

# List teachers / Перечислить учителей

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# List teachers (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **director** view a page of the school's **teachers**. The list can be filtered by name or phone number, and sorted. It only reads data and changes nothing.

## Who can use it

Only directors. System admins, teachers, students, and anyone not logged in are refused.

The list only ever includes teachers. It never includes directors, students, or system admins.

## Input

All of this is optional. Without any of it, the director gets the first 10 teachers, newest first.

| Information | What it does |
|---|---|
| First name | Shows only teachers whose first name contains this text |
| Last name | Shows only teachers whose last name contains this text |
| Phone number | Shows only teachers whose phone number contains this text |
| Sort by | Sorts by created date (default), first name, last name, or status |
| Order | Orders by ascending or descending (default) |
| Skip | How many results to skip, from 0 to 1,000 (default 0) |
| Limit | How many results to return, from 1 to 100 (default 10) |

The system checks this information before searching:

- Every filter (first name, last name, and phone number) must be 3 to 20 characters long. A filter made only of spaces is refused.
- Capital letters don't matter. Extra spaces in names are collapsed, and spaces in a phone number are removed. The length is checked after this clean-up, so spaces around a filter don't count toward it.
- Filters match any part of the value, not only the beginning. Characters like `%`, `_` and `/` are treated as ordinary characters, not as wildcards.
- When several filters are given, a teacher must match **all** of them.
- A filter containing control characters, such as the null character, is refused.
- Teachers with the same sort value are always ordered by their internal ID, in the same direction as the chosen order, so the order is stable between requests.
- Sorting by status is alphabetical by the status name.

## Output

A page of results with these details for each teacher:

- First name, last name, and middle name (the middle name is empty if the teacher has none)
- Phone number
- Status

The page also reports:

- the total number of matching teachers
- the skip and limit that were used
- whether a further page can be requested

ID, email, address, and password details are never included. Teachers are listed whatever their status: active, inactive, or pending activation.

If nobody matches, the director gets an empty list with a total of 0. This is not an error.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| Logged in, but not as a director | Refused (access denied) |
| A filter is too short/long, only spaces, or contains control characters; the sort field or order is not one of the allowed values; skip or limit is outside its range | Refused, with a message saying which parameter is wrong |
| The director has sent too many requests too quickly (more than 15 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. No technical details are shown to the user |

## Rules to be aware of

- Only teachers are listed. Directors, system admins, and students are always excluded.
- No status filtering is applied, so inactive and pending-activation teachers appear in the list.
- Each director is limited to 15 requests per minute. The limit is per director, so one director reaching it doesn't block the others.
- This function has no side effects. It sends no emails and changes no data.

## Limitations and trade-offs

- **Paging depth is capped.** Skip can't exceed 1,000 and limit can't exceed 100, so paging reaches at most the first 1,100 results of a search. This is intentional for the project's small data size. Once the next skip would exceed 1,000, "more results" shows false even if more matching teachers exist; the total still shows the real count. To find a teacher beyond that, narrow the search with filters.
- **Short names can't be found with the name filters.** A first or last name can be as short as 2 letters, but the name filters need at least 3 characters. A teacher whose first or last name has only 2 letters therefore can't be found with that name filter, because a longer filter never matches a shorter name. To find such a teacher, use another filter (for example, the phone number or the other name) or browse the list.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Перечислить учителей (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **директору** просматривать страницу со списком **учителей** школы. Список можно фильтровать по имени или номеру телефона и сортировать. Функция только читает данные и ничего не изменяет.

## Кто может использовать

Только директора. Системным администраторам, учителям, ученикам и неавторизованным пользователям отказано в доступе.

В списке бывают только учителя. Директоров, учеников и системных администраторов в нём никогда нет.

## Входные данные

Всё перечисленное необязательно. Если ничего не указано, директор получит первых 10 учителей, сначала самых новых.

| Информация | Что делает |
|---|---|
| Имя | Показывает только учителей, у которых имя содержит этот текст |
| Фамилия | Показывает только учителей, у которых фамилия содержит этот текст |
| Номер телефона | Показывает только учителей, у которых номер телефона содержит этот текст |
| Сортировка (sort by) | Сортирует по дате создания (по умолчанию), имени, фамилии или статусу |
| Порядок (order) | Сортирует по возрастанию или убыванию (по умолчанию) |
| Пропустить (skip) | Сколько результатов пропустить, от 0 до 1 000 (по умолчанию 0) |
| Количество (limit) | Сколько результатов вернуть, от 1 до 100 (по умолчанию 10) |

Перед поиском система проверяет эти данные:

- Каждый фильтр (по имени, фамилии и номеру телефона) должен содержать от 3 до 20 символов. Фильтр, состоящий только из пробелов, отклоняется.
- Регистр букв не важен. Лишние пробелы в именах сворачиваются, а в номере телефона удаляются. Длина проверяется после этой очистки, поэтому пробелы вокруг фильтра в неё не входят.
- Фильтры ищут совпадение в любой части значения, а не только в начале. Символы `%`, `_` и `/` воспринимаются как обычные символы, а не как шаблоны.
- Если указано несколько фильтров, учитель должен соответствовать **всем** сразу.
- Фильтр с управляющими символами (например, нулевым символом) отклоняется.
- Учителя с одинаковым значением сортировки всегда упорядочены по внутреннему ID в том же направлении, что и выбранный порядок, поэтому порядок остаётся стабильным между запросами.
- Сортировка по статусу выполняется по алфавиту, по названию статуса.

## Выходные данные

Страницу результатов, где для каждого учителя указано:

- Имя, фамилия и отчество (если отчества нет, поле пустое)
- Номер телефона
- Статус

Вместе со страницей возвращается:

- общее количество подходящих учителей
- использованные значения skip и limit
- признак того, можно ли запросить следующую страницу

ID, email, адрес и данные о пароле никогда не возвращаются. Учителя показываются при любом статусе: активные, неактивные и ожидающие активации.

Если никто не подошёл, директор получит пустой список с общим количеством 0. Это не ошибка.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (не авторизован) |
| Пользователь вошёл, но не как директор | Отказ (доступ запрещён) |
| Фильтр слишком короткий/длинный, состоит только из пробелов или содержит управляющие символы; поле или порядок сортировки не из допустимых; skip или limit вне допустимого диапазона | Отказ с сообщением о том, какой параметр неверен |
| Директор отправил слишком много запросов слишком быстро (больше 15 в минуту) | Отказ, нужно подождать перед новой попыткой |
| Непредвиденная системная ошибка | Общая ошибка. Технические подробности пользователю не показываются |

## Правила, о которых стоит знать

- В списке только учителя. Директора, системные администраторы и ученики всегда исключены.
- Фильтрация по статусу не применяется, поэтому в списке есть неактивные учителя и учителя, ожидающие активации.
- Каждый директор ограничен 15 запросами в минуту. Лимит действует на каждого директора отдельно, поэтому исчерпание лимита одним директором не блокирует остальных.
- У функции нет побочных эффектов. Она не отправляет письма и не изменяет данные.

## Ограничения

- **Глубина просмотра ограничена.** Skip не может превышать 1 000, а limit не может превышать 100, поэтому листание доходит максимум до первых 1 100 результатов поиска. Это сделано намеренно, учитывая небольшой объём данных проекта. Если следующее значение skip превысило бы 1 000, признак «есть ещё результаты» равен false, даже если подходящие учителя ещё есть; общее количество при этом остаётся настоящим. Чтобы найти учителя за этим пределом, нужно сузить поиск фильтрами.
- **Короткие имена нельзя найти фильтрами по имени.** Имя или фамилия могут состоять всего из 2 букв, но фильтры по имени требуют не менее 3 символов. Поэтому учителя, у которого имя или фамилия состоит из 2 букв, нельзя найти этим фильтром: более длинный фильтр не совпадёт с более коротким именем. Чтобы найти такого учителя, используйте другой фильтр (например, по номеру телефона или по другой части имени) или просмотрите список.

[Back to top / Наверх](#top)