<a id="top"></a>

# Date of birth validator

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Date of birth validator (English)

[Switch to Russian / Перейти на русский](#russian)

**Module:** `users/utils/validators.py`
**Functions:** `validate_date_of_birth_student`, `validate_date_of_birth_non_student`
(both delegate to the private `_validate_date_of_birth`)
**Used by:** the `date_of_birth` field validator on `CreateUserAdmin` and any
profile-update schema that accepts a birth date.

## Purpose

Checks that a submitted date of birth is a real past date and that the resulting
age falls within the allowed range for the user's category (student or
non-student). Age is calculated against the current date in the school's
timezone.

## Signatures

    validate_date_of_birth_student(birth_date: date, today: date | None = None) -> date
    validate_date_of_birth_non_student(birth_date: date, today: date | None = None) -> date

| Parameter | Description |
|---|---|
| `birth_date` | Date of birth submitted by the client. |
| `today` | Optional reference date. Production code omits it, so the school's current date is used. Tests pass a fixed date instead of mocking the clock. |

**Returns:** `birth_date` unchanged.
**Raises:** `PydanticCustomError`, reported as a 422 error located at `date_of_birth`.

## Age limits

| Category | Roles | Minimum age | Maximum age | Constants |
|---|---|---|---|---|
| Student | `STUDENT` | 6 | 21 | `STUDENT_MIN_AGE`, `STUDENT_MAX_AGE` |
| Non-student | `TEACHER`, `DIRECTOR` | 19 | 70 | `NON_STUDENT_MIN_AGE`, `NON_STUDENT_MAX_AGE` |

Limits are inclusive: a person who is exactly 6 (student) or exactly 70
(non-student) is accepted. The ranges overlap at 19-21, so the role alone decides
which range applies.

## Processing steps

1. Determine "today" once: the `today` argument if given, otherwise the current
   date in `SCHOOL_TIMEZONE` (`school_today()`).
2. Reject the value if `birth_date >= today`.
3. Calculate the age in whole years: the year difference, minus one if the
   birthday has not yet occurred this year.
4. Reject the value if the age is below the minimum or above the maximum.
5. Return `birth_date`.

"Today" is computed once and reused, so the checks cannot disagree around midnight.

## Error codes

| Code | Message | Condition |
|---|---|---|
| `date_of_birth_not_in_past` | Date of birth must be in the past | `birth_date` is today or in the future. |
| `date_of_birth_too_young` | `<Student/User>` must be at least N years old | Age is below the minimum. |
| `date_of_birth_too_old` | `<Student/User>` must be N years old or younger | Age is above the maximum. |

## Role selection

The schema field validator picks the function by role. `role` is declared before
`date_of_birth` in `CreateUserAdmin`, so it is already validated when the birth
date is checked. If `role` itself is invalid, the birth-date check is skipped and
only the role error is reported.

## Configuration

| Setting | Purpose |
|---|---|
| `SCHOOL_TIMEZONE` | IANA timezone name (for example `Asia/Tashkent`). Validated at startup, so a typo stops the app from starting. Requires the `tzdata` package on Windows. |

## Examples (today = 2026-03-10)

| Birth date | Student | Non-student |
|---|---|---|
| `2026-03-10` | Rejected, not in past | Rejected, not in past |
| `2020-03-10` (age 6) | Accepted | Rejected, too young |
| `2020-03-11` (age 5) | Rejected, too young | Rejected, too young |
| `2004-03-11` (age 21) | Accepted | Accepted |
| `2004-03-10` (age 22) | Rejected, too old | Accepted |
| `1955-03-11` (age 70) | Rejected, too old | Accepted |
| `1955-03-10` (age 71) | Rejected, too old | Rejected, too old |

## Design notes

- Dates of birth have no time component. Only the reference "today" depends on a
  timezone, and it uses the school's local date, not UTC, so the result matches
  what school staff see.
- The error is raised from a field validator, so the client can attach it to the
  `date_of_birth` field.
- Age limits are constants in `user_constants`, not literals in the logic.

## Limitations

- Age is calculated for the registration date only; it is not rechecked later
  (for example when a student passes the maximum age).
- A single school timezone is supported.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Date of birth validator (Русский)

[Switch to English / Перейти на английский](#english)

**Модуль:** `users/utils/validators.py`
**Функции:** `validate_date_of_birth_student`, `validate_date_of_birth_non_student`
(обе вызывают приватную `_validate_date_of_birth`)
**Используется в:** валидаторе поля `date_of_birth` схемы `CreateUserAdmin` и
в любых схемах обновления профиля, принимающих дату рождения.

## Назначение

Проверяет, что переданная дата рождения является реальной датой в прошлом, а
возраст укладывается в допустимый диапазон для категории пользователя
(ученик или не ученик). Возраст считается относительно текущей даты в часовом
поясе школы.

## Сигнатуры

    validate_date_of_birth_student(birth_date: date, today: date | None = None) -> date
    validate_date_of_birth_non_student(birth_date: date, today: date | None = None) -> date

| Параметр | Описание |
|---|---|
| `birth_date` | Дата рождения, отправленная клиентом. |
| `today` | Необязательная опорная дата. В рабочем коде не передаётся, используется текущая дата школы. В тестах передаётся фиксированная дата вместо подмены часов. |

**Возвращает:** `birth_date` без изменений.
**Исключение:** `PydanticCustomError`, возвращается как ошибка 422 для поля `date_of_birth`.

## Возрастные ограничения

| Категория | Роли | Мин. возраст | Макс. возраст | Константы |
|---|---|---|---|---|
| Ученик | `STUDENT` | 6 | 21 | `STUDENT_MIN_AGE`, `STUDENT_MAX_AGE` |
| Не ученик | `TEACHER`, `DIRECTOR` | 19 | 70 | `NON_STUDENT_MIN_AGE`, `NON_STUDENT_MAX_AGE` |

Границы включительно: человек ровно 6 лет (ученик) или ровно 70 лет (не ученик)
принимается. Диапазоны пересекаются на 19-21 годах, поэтому нужный диапазон
определяется только ролью.

## Шаги обработки

1. «Сегодня» определяется один раз: аргумент `today`, если он передан, иначе
   текущая дата в `SCHOOL_TIMEZONE` (`school_today()`).
2. Значение отклоняется, если `birth_date >= today`.
3. Считается возраст в полных годах: разница лет минус один, если день рождения
   в этом году ещё не наступил.
4. Значение отклоняется, если возраст меньше минимума или больше максимума.
5. Возвращается `birth_date`.

Дата «сегодня» вычисляется один раз и переиспользуется, поэтому проверки не
могут разойтись около полуночи.

## Коды ошибок

| Код | Сообщение | Условие |
|---|---|---|
| `date_of_birth_not_in_past` | Date of birth must be in the past | `birth_date` — сегодня или в будущем. |
| `date_of_birth_too_young` | `<Student/User>` must be at least N years old | Возраст меньше минимума. |
| `date_of_birth_too_old` | `<Student/User>` must be N years old or younger | Возраст больше максимума. |

## Выбор функции по роли

Валидатор поля в схеме выбирает функцию по роли. В `CreateUserAdmin` поле `role`
объявлено раньше `date_of_birth`, поэтому к моменту проверки даты рождения оно
уже провалидировано. Если сама роль некорректна, проверка даты пропускается и
возвращается только ошибка роли.

## Конфигурация

| Параметр | Назначение |
|---|---|
| `SCHOOL_TIMEZONE` | Название часового пояса IANA (например, `Asia/Tashkent`). Проверяется при запуске, поэтому опечатка останавливает запуск приложения. В Windows нужен пакет `tzdata`. |

## Примеры (сегодня = 2026-03-10)

| Дата рождения | Ученик | Не ученик |
|---|---|---|
| `2026-03-10` | Отклонено, не в прошлом | Отклонено, не в прошлом |
| `2020-03-10` (6 лет) | Принято | Отклонено, слишком молод |
| `2020-03-11` (5 лет) | Отклонено, слишком молод | Отклонено, слишком молод |
| `2004-03-11` (21 год) | Принято | Принято |
| `2004-03-10` (22 года) | Отклонено, слишком стар | Принято |
| `1955-03-11` (70 лет) | Отклонено, слишком стар | Принято |
| `1955-03-10` (71 год) | Отклонено, слишком стар | Отклонено, слишком стар |

## Примечания по реализации

- У даты рождения нет времени. От часового пояса зависит только опорная дата
  «сегодня»: используется локальная дата школы, а не UTC, поэтому результат
  совпадает с тем, что видят сотрудники школы.
- Ошибка выбрасывается из валидатора поля, поэтому клиент может привязать её к
  полю `date_of_birth`.
- Возрастные границы вынесены в константы `user_constants`, а не записаны
  числами в логике.

## Ограничения

- Возраст проверяется только на дату регистрации и позже не пересчитывается
  (например, когда ученик превышает максимальный возраст).
- Поддерживается один часовой пояс школы.

[Back to top / Наверх](#top)