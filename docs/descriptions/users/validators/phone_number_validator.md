<a id="top"></a>

# Phone number validator

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Phone number validator (English)

[Switch to Russian / Перейти на русский](#russian)

**Module:** `users/utils/validators.py`
**Used by:** the `phone_number` field validator in the user schemas
(`CreateUserAdmin` and the profile-update schemas)

## Purpose

Validates a phone number submitted in international format and normalizes it to
a canonical form (`+` followed by digits, no spaces). The canonical form is what
is stored, so the unique constraint on `users.phone_number` compares like with
like regardless of how the number was typed.

## Signature

    validate_phone_number(phone_number: str) -> str

**Returns:** the normalized number, for example `+998901234567`.
**Raises:** `PydanticCustomError` with code `invalid_phone_number`, reported as a
422 error located at the field.

## Processing steps

1. Trim leading and trailing whitespace.
2. Check the format of the trimmed value: `+`, a non-zero digit, then digits,
   optionally separated by single spaces.
3. Remove the spaces and count the digits.
4. Check that the digit count is within the allowed range.
5. Return `+` followed by the digits.

## Validation rules

| Rule | Value |
|---|---|
| Prefix | Must start with `+` |
| Digit count | 8-15, `+` and spaces not counted (`PHONE_MIN_DIGITS`, `PHONE_MAX_DIGITS`) |
| First digit | 1-9 (country codes do not start with 0) |
| Allowed characters | ASCII digits 0-9, single spaces, one leading `+` |
| Spaces | After trimming, only single spaces between two digits; surrounding whitespace is removed |
| Any other symbol | Not allowed (hyphens, parentheses, dots, letters, non-ASCII digits) |

## Error code

| Code | Condition |
|---|---|
| `invalid_phone_number` | Any rule above is violated. |

## Examples

| Input | Result |
|---|---|
| `+998901234567` | Accepted |
| `+998 90 123 45 67` | Accepted, returned as `+998901234567` |
| `  +7 999 123 45 67 ` | Accepted, returned as `+79991234567` |
| `+992 00 123 4567` | Accepted, returned as `+992001234567` (only the first digit cannot be 0) |
| `+12345678` / `+123456789012345` | Accepted (8 / 15 digits) |
| `998901234567` | Rejected, no `+` |
| `+1234567` / `+1234567890123456` | Rejected, 7 / 16 digits |
| `+0123456789` | Rejected, leading 0 |
| `+998  90 123 45 67` | Rejected, consecutive spaces |
| `+ 998901234567` | Rejected, space after `+` |
| `+998-90-123-45-67` | Rejected, hyphen |

## Design notes

- The format is checked on the original string, because removing spaces first
  would hide consecutive or misplaced spaces.
- The stored value is at most 16 characters, which fits the `String(20)` column.
- The schema keeps only `max_length=30` as an input-size guard. That is the
  longest valid input after trimming (`+`, 15 digits, 14 single spaces). The
  limit applies to the raw value, so a heavily padded number can be rejected by
  the schema before this validator runs. Real validation is here.
- `[0-9]` is used instead of `\d`, so look-alike non-ASCII digits cannot bypass
  the unique constraint.

## Limitations

- The number is not checked against real country codes or national formats.
- A local number typed with `+` (for example `+901234567` instead of
  `+998901234567`) is accepted and treated as a different number.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Phone number validator (Русский)

[Switch to English / Перейти на английский](#english)

**Модуль:** `users/utils/validators.py`
**Используется в:** валидаторе поля `phone_number` в схемах пользователей
(`CreateUserAdmin` и схемы обновления профиля)

## Назначение

Проверяет номер телефона в международном формате и приводит его к
каноническому виду (`+` и цифры без пробелов). Именно этот вид сохраняется в
базе, поэтому уникальное ограничение `users.phone_number` сравнивает номера
одинаково независимо от того, как они были введены.

## Сигнатура

    validate_phone_number(phone_number: str) -> str

**Возвращает:** нормализованный номер, например `+998901234567`.
**Исключение:** `PydanticCustomError` с кодом `invalid_phone_number`,
возвращается как ошибка 422 для поля.

## Шаги обработки

1. Удаляются пробельные символы по краям.
2. Проверяется формат обрезанного значения: `+`, ненулевая цифра, затем цифры,
   при необходимости разделённые одиночными пробелами.
3. Пробелы удаляются, подсчитывается количество цифр.
4. Проверяется, что количество цифр в допустимом диапазоне.
5. Возвращается `+` и цифры.

## Правила валидации

| Правило | Значение |
|---|---|
| Префикс | Должен начинаться с `+` |
| Количество цифр | 8-15, `+` и пробелы не считаются (`PHONE_MIN_DIGITS`, `PHONE_MAX_DIGITS`) |
| Первая цифра | 1-9 (коды стран не начинаются с 0) |
| Допустимые символы | ASCII-цифры 0-9, одиночные пробелы, один `+` в начале |
| Пробелы | После обрезки только одиночные пробелы между двумя цифрами; пробельные символы по краям удаляются |
| Любые другие символы | Запрещены (дефисы, скобки, точки, буквы, не-ASCII цифры) |

## Код ошибки

| Код | Условие |
|---|---|
| `invalid_phone_number` | Нарушено любое из правил выше. |

## Примеры

| Ввод | Результат |
|---|---|
| `+998901234567` | Принято |
| `+998 90 123 45 67` | Принято, возвращается `+998901234567` |
| `  +7 999 123 45 67 ` | Принято, возвращается `+79991234567` |
| `+992 00 123 4567` | Принято, возвращается `+992001234567` (0 запрещён только первой цифрой) |
| `+12345678` / `+123456789012345` | Принято (8 / 15 цифр) |
| `998901234567` | Отклонено, нет `+` |
| `+1234567` / `+1234567890123456` | Отклонено, 7 / 16 цифр |
| `+0123456789` | Отклонено, ведущий 0 |
| `+998  90 123 45 67` | Отклонено, пробелы подряд |
| `+ 998901234567` | Отклонено, пробел после `+` |
| `+998-90-123-45-67` | Отклонено, дефис |

## Примечания по реализации

- Формат проверяется на исходной строке, потому что предварительное удаление
  пробелов скрыло бы пробелы подряд и пробелы в неправильных местах.
- Сохраняемое значение не длиннее 16 символов и помещается в колонку `String(20)`.
- В схеме остаётся только `max_length=30` как защита от слишком больших данных.
  Это длина самого длинного допустимого ввода после обрезки (`+`, 15 цифр, 14
  одиночных пробелов). Ограничение действует на исходное значение, поэтому номер
  с большим количеством пробелов по краям может быть отклонён схемой ещё до
  этого валидатора. Основная проверка выполняется здесь.
- Используется `[0-9]`, а не `\d`, чтобы похожие не-ASCII цифры не обходили
  уникальное ограничение.

## Ограничения

- Номер не сверяется с реальными кодами стран и национальными форматами.
- Местный номер, введённый с `+` (например, `+901234567` вместо
  `+998901234567`), принимается и считается другим номером.

[Back to top / Наверх](#top)