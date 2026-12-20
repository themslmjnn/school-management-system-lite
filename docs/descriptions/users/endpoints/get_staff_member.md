<a id="top"></a>

# Get staff member / Получить сотрудника

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Get staff member (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a **system admin** view the full details of one staff member: a **director** or a **teacher**. The admin picks the person by their user ID.

## Who can use it

Only system admins. Teachers, directors, students, and anyone not logged in are refused.

Only staff can be viewed this way. System admins and students can't, even if the ID exists. Their IDs are treated as if no such staff member exists.

## Input

| Information | Required? |
|---|---|
| User ID of the staff member (a whole number from 1 to 2,147,483,647) | Yes |

## Outcome

The admin receives:

| Information |
|---|
| ID |
| First name |
| Last name |
| Middle name (empty if none) |
| Role (director or teacher) |
| Account status |
| Date of birth |
| Home address (empty if none) |
| Phone number |
| Email address |
| Date and time the account was created |

The details never include a password or any other login secret.

Staff are returned in **any account status**: pending activation, active, or inactive.

## Successful flow

1. The system checks that the caller is a logged-in system admin.
2. It looks for a saved copy of this staff member's details in the cache (Redis).
3. If a saved copy exists, it is returned right away and the database is not asked.
4. If not, the staff member is loaded from the database, but only if their role is director or teacher.
5. The details are returned and a copy is saved in the cache for 15 minutes.

A person who isn't found is never saved in the cache.

## Caching

- Saved copies live for **15 minutes**.
- Redis is optional and non-authoritative. If it is switched off or can't be reached, the request still works and reads from the database.
- Staff and students use **separate cache entries**, so this function can never return a saved student record.
- Every change to a user removes that user's saved copy, so admins normally see fresh data (see the limitation below).

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| Logged in as a system admin, but the account is inactive | Refused (the account is inactive) |
| Logged in, but not as a system admin | Refused (access denied) |
| The user ID is not a whole number, or is outside 1 to 2,147,483,647 | Refused, with a message saying the ID is invalid |
| No user has this ID | Refused (a custom error is returned) |
| The user exists but is a system admin or a student | Refused (a custom error is returned), the same as an unknown ID |
| The admin has sent too many requests too quickly (more than 10 in one minute, including requests that end in "user not found") | Refused, and they must wait before trying again |
| An unexpected system problem | A general error, and no technical details are shown to the user |

No user data is changed in any case. The only thing this function writes is the saved copy in the cache (see Caching).

## Rules to be aware of

- Only directors and teachers can be viewed. Looking up an admin or a student ID gives the same "user not found" result as an unknown ID, so the answer doesn't reveal that the ID belongs to someone else.
- Inactive and pending activation staff can be viewed. The status is part of the result.
- Each admin is limited to 10 requests per minute for this function. The limit is per admin, so one admin reaching it doesn't block the others.

## Limitations and trade-offs

- **Cached details can be out of date for up to 15 minutes.** Every change to a user tries to remove that user's saved copy. If Redis can't be reached at that moment, the copy is not removed. The problem is only written to the server log, and the admin is not told. Once Redis is back, this function may return the old details until the saved copy expires. The database always holds the correct data, and this was accepted as a limitation for the learning project.
- **A saved copy in an outdated format causes an error.** If a saved copy no longer matches the current format of the details (for example, after an application update changes the response), this function does not fall back to the database. It returns a general error until the saved copy expires or a change to that user removes it. A saved copy that is not valid data at all is simply ignored, and the details are read from the database. This was accepted as a limitation for the learning project.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Получить сотрудника (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** посмотреть все данные одного сотрудника школы: **директора** или **учителя**. Сотрудник выбирается по его ID.

## Кто может использовать

Только системные администраторы. Учителям, директорам, ученикам и тем, кто не вошёл в систему, будет отказано.

Таким способом можно посмотреть только сотрудников. Системных администраторов и учеников посмотреть нельзя, даже если такой ID существует. Для этой функции их ID выглядят так, будто сотрудника с таким номером нет.

## Входные данные

| Информация | Обязательно? |
|---|---|
| ID сотрудника (целое число от 1 до 2 147 483 647) | Да |

## Выходные данные

Администратор получает:

| Информация |
|---|
| ID |
| Имя |
| Фамилия |
| Отчество, пусто, если не указано |
| Роль (director или teacher) |
| Статус аккаунта |
| Дата рождения |
| Домашний адрес, пусто, если не указан |
| Номер телефона |
| Адрес электронной почты |
| Дата и время создания аккаунта |

В ответ никогда не попадает пароль и другие данные для входа.

Сотрудник возвращается **в любом статусе аккаунта**: ожидает активации (PENDING_ACTIVATION), активен (ACTIVE) или неактивен (INACTIVE).

## Успешный сценарий

1. Система проверяет, что запрос отправил вошедший в систему системный администратор.
2. Система ищет в кэше (Redis) сохранённую копию данных этого сотрудника.
3. Если копия есть, она сразу возвращается, к базе данных система не обращается.
4. Если копии нет, сотрудник загружается из базы данных, но только если его роль director или teacher.
5. Данные возвращаются администратору, а их копия сохраняется в кэше на 15 минут.

Если сотрудник не найден, в кэш ничего не записывается.

## Кэширование

- Сохранённая копия хранится **15 минут**.
- Redis не обязателен. Если он выключен или недоступен, функция всё равно работает и берёт данные из базы.
- Для сотрудников и учеников используются **разные записи (ключи) кэша**, поэтому эта функция никогда не вернёт сохранённые данные ученика.
- Любое изменение пользователя удаляет его сохранённую копию, поэтому администратор обычно видит актуальные данные (см. ограничение ниже).

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (не авторизован) |
| Пользователь вошёл как системный администратор, но его аккаунт неактивен | Отказ (аккаунт неактивен) |
| Пользователь вошёл, но не как системный администратор | Отказ (доступ запрещён) |
| ID не является целым числом или выходит за пределы от 1 до 2 147 483 647 | Отказ с сообщением, что ID указан неверно |
| Пользователя с таким ID нет | Отказ (возвращается соответствующая ошибка) |
| Пользователь существует, но он системный администратор или ученик | Отказ (возвращается соответствующая ошибка), так же как и для неизвестного ID |
| Администратор отправил слишком много запросов за короткое время (более 10 за одну минуту, включая запросы, завершившиеся ответом «пользователь не найден») | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка, технические подробности пользователю не показываются |

Во всех случаях данные пользователей не изменяются. Единственное, что функция записывает, это сохранённая копия в кэше (см. раздел «Кэширование»).

## Правила, о которых стоит знать

- Посмотреть можно только директоров и учителей. Если ввести ID администратора или ученика, ответ будет таким же, как для несуществующего ID: «пользователь не найден». Так ответ не раскрывает, что этот ID принадлежит другому человеку.
- Неактивных сотрудников и тех, кто ещё не активировал аккаунт, посмотреть можно. Статус входит в ответ.
- Каждый администратор ограничен 10 запросами в минуту для этой функции. Ограничение действует для каждого администратора отдельно, поэтому достижение лимита одним администратором не блокирует остальных.

## Ограничения

- **Данные из кэша могут быть устаревшими до 15 минут.** При любом изменении пользователя система пытается удалить его сохранённую копию. Если в этот момент Redis недоступен, копия не удаляется. О проблеме остаётся только запись в журнале сервера, администратору об этом не сообщается. Когда Redis снова заработает, функция может возвращать старые данные, пока срок хранения копии не истечёт. В базе данных всегда лежат верные данные. Это принято как ограничение учебного проекта.
- **Сохранённая копия в устаревшем формате вызывает ошибку.** Если сохранённая копия больше не соответствует текущему формату данных (например, после обновления приложения, которое изменило ответ), функция не переключается на базу данных. Она возвращает общую ошибку, пока срок хранения копии не истечёт или её не удалит изменение этого пользователя. Если сохранённая копия вообще не является корректными данными, она просто игнорируется, и данные берутся из базы. Это принято как ограничение учебного проекта.

[Back to top / Наверх](#top)