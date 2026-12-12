# Get student / Получить ученика

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Get student (English)

## What it does

Lets a **system admin** open the full profile of one student by their ID. It is read-only: nothing in the system changes when it is used.

## Who can use it

Only system admins. Directors, teachers, students, and anyone not logged in are refused.

## Input

Only the student's ID, which is part of the address of the request. It must be a whole number from 1 to 2,147,483,647. Anything else (zero, a negative number, a number that is too large, or text) is refused before the system looks for the student.

## Outcome

| Information | Notes |
|---|---|
| ID | |
| First name, last name | |
| Middle name | Empty if the student has none |
| Role | Always "student" |
| Status | See below |
| Date of birth | |
| Home address | Empty if not provided |
| Phone number | |
| Email address | |
| Date and time the account was created | |

The response never includes a password or any password data.

The student can have **any** status: pending activation, active, inactive, expelled, withdrawn, or graduated. This function does not hide students based on their status.

## Successful flow

1. The system first looks for a saved copy of this student's details in the cache (Redis, a fast temporary storage). If one is found, it is returned immediately.
2. If there is no saved copy, the system looks the student up in the database. Only users with the role **student** are considered.
3. If the student is found, their details are saved in the cache for **15 minutes** and returned to the admin.

When a student's data is changed through the system (identity, email, account status, graduation, withdrawal, expulsion), the saved copy is deleted, so the next request reads fresh data.

If the cache is unavailable, the system quietly reads from the database instead. The admin still gets an answer, just not from the cache.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (access denied) |
| Logged in, but not as a system admin | Refused (not allowed) |
| The ID is not a whole number from 1 to 2,147,483,647 | Refused, with a message saying the ID is invalid |
| No user has this ID | Refused (user not found) |
| A user with this ID exists, but is not a student (admin, director, or teacher) | Refused (user not found) |
| The admin has sent too many requests too quickly (more than 10 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error, with no technical details shown to the user |

A non-student user and a missing user give exactly the same answer. This function does not reveal whether a staff member or admin exists under that ID. Staff are looked up through their own function.

## Rules to be aware of

- Only users with the role student can be found here, whatever their status.
- Each admin is limited to 10 requests per minute. The limit is per admin, so one admin reaching it doesn't block the others.
- Requests that end with "user not found" also count toward the limit.

## Limitations and trade-offs

- **Data can be up to 15 minutes old if it was changed outside the system's own functions.** The saved copy is deleted when data is changed through the system, but a direct edit in the database does not delete it. In that case the admin could see old data until the copy expires.
- **Profile only.** The response does not include the student's group, subject enrollments, or the admin who created the account. Those are available through other functions.

[Back to top / Наверх](#get-student--получить-ученика)

---

<a id="russian"></a>

# Получить ученика (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет **системному администратору** открыть полный профиль одного ученика по его ID. Функция только читает данные: ничего в системе она не меняет.

## Кто может использовать

Только системные администраторы. Директорам, учителям, ученикам и тем, кто не вошёл в систему, будет отказано.

## Входные данные

Только ID ученика, он входит в адрес запроса. Это должно быть целое число от 1 до 2 147 483 647. Если указать что-то другое (ноль, отрицательное или слишком большое число, текст), запрос отклоняется ещё до поиска ученика.

## Выходные данные

| Данные | Примечание |
|---|---|
| ID | |
| Имя, фамилия | |
| Отчество | Пусто, если у ученика его нет |
| Роль | Всегда «student» |
| Статус | См. ниже |
| Дата рождения | |
| Домашний адрес | Пусто, если не указан |
| Номер телефона | |
| Электронная почта | |
| Дата и время создания аккаунта | |

В ответе никогда нет пароля и никаких данных, связанных с паролем.

У ученика может быть **любой** статус: ожидает активации, активен, неактивен, отчислен, отчислен по собственному желанию, выпущен. Функция не скрывает учеников по статусу.

## Успешный сценарий

1. Сначала система ищет в кеше (Redis, быстрое временное хранилище) сохранённую копию данных этого ученика. Если копия есть, она сразу возвращается.
2. Если копии нет, система ищет ученика в базе данных. Учитываются только пользователи с ролью **student**.
3. Если ученик найден, его данные сохраняются в кеше на **15 минут** и возвращаются администратору.

Когда данные ученика меняются через систему (личные данные, почта, статус аккаунта, выпуск, выбытие, отчисление), сохранённая копия удаляется, и следующий запрос получает свежие данные.

Если кеш недоступен, система просто берёт данные из базы. Администратор всё равно получает ответ, только не из кеша.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (доступ запрещён) |
| Пользователь вошёл, но не как системный администратор | Отказ (действие не разрешено) |
| ID не является целым числом от 1 до 2 147 483 647 | Отказ с сообщением о том, что ID указан неверно |
| Пользователя с таким ID нет | Отказ (пользователь не найден) |
| Пользователь с таким ID есть, но он не ученик (админ, директор или учитель) | Отказ (пользователь не найден) |
| Администратор отправил слишком много запросов за короткое время (более 10 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка, технические подробности пользователю не показываются |

Если пользователя с таким ID нет и если он существует, но не ученик, ответ одинаковый. Функция не раскрывает, существует ли под этим ID сотрудник или администратор. Сотрудников ищут отдельной функцией.

## Правила, о которых стоит знать

- Здесь можно найти только пользователей с ролью student, каким бы ни был их статус.
- Каждый администратор ограничен 10 запросами в минуту. Лимит действует для каждого администратора отдельно, поэтому достижение лимита одним из них не блокирует остальных.
- Запросы, закончившиеся ответом «пользователь не найден», тоже входят в лимит.

## Ограничения

- **Данные могут устареть на срок до 15 минут, если их изменили в обход функций системы.** Сохранённая копия удаляется при изменении данных через систему, но при правке прямо в базе данных она не удаляется. Тогда администратор может видеть старые данные, пока копия не истечёт.
- **Только профиль.** В ответе нет группы ученика, записей на предметы и сведений о том, какой администратор создал аккаунт. Это можно получить другими функциями.

[Back to top / Наверх](#get-student--получить-ученика)