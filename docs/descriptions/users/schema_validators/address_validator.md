<a id="top"></a>

# Address validator

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Address validator (English)

[Switch to Russian / Перейти на русский](#russian)

**Module:** `users/utils/validators.py`
**Used by:** the `address` field validator in the user schemas
(`CreateUserAdmin` and the profile-update schema)

## Purpose

Normalizes the optional address so that only clean, single-line text is stored.
Empty or whitespace-only input is treated as "no address".

## Signature

    validate_address(cls, address: str) -> str | None

**Returns:** the normalized address.
**Raises:** `PydanticCustomError`, reported as a 422 error located at `address`.

## Processing steps

1. Collapse whitespace: trim the ends and replace any run of whitespace
   (spaces, tabs, line breaks) with a single space.
2. If nothing remains, return `None`.
3. Check the length of the normalized value.
4. Reject the value if it contains control characters.
5. Return the normalized value.

## Validation rules

| Rule | Value |
|---|---|
| Presence | Optional |
| Maximum length | 150 characters, measured after normalization (`ADDRESS_MAX_LENGTH`, matches the `String(150)` column) |
| Whitespace | Collapsed to single spaces; the result is one line |
| Empty or whitespace-only | Stored as `NULL`, never as an empty string |
| Control characters | Not allowed (for example `\x00`) |
| Other characters | Not restricted: letters of any script, digits, and punctuation such as `,` `/` `#` are allowed |

## Error codes

| Code | Condition |
|---|---|
| `invalid_address_length` | Normalized length exceeds 150. |
| `invalid_address_characters` | Contains a control character. |

## Examples

| Input | Result |
|---|---|
| `"   "` | `None` |
| `"  12  Main \n St  "` | Accepted, returned as `12 Main St` |
| `"Tashkent, Chilanzar 7, apt. 12/3"` | Accepted |
| 150-character address | Accepted |
| 151-character address | Rejected, length |
| `"Main St\x00"` | Rejected, control character |

## Design notes

- Length is validated here, not with `Field(max_length=150)`, because a Field
  constraint runs before normalization and would count padding. The schema keeps
  a generous `max_length` (200) only as an input-size guard.
- Empty strings become `None`, so the column holds either a real address or
  `NULL`.
- Control characters are rejected because PostgreSQL cannot store `\x00` in text
  columns; without this check such input causes a 500 error.
- The character set is deliberately not restricted, because real addresses
  contain many symbols and scripts.

## Limitations

- There is no check that the address is real.
- Line breaks inside an address are not preserved.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Address validator (Русский)

[Switch to English / Перейти на английский](#english)

**Модуль:** `users/utils/validators.py`
**Используется в:** валидаторе поля `address` в схемах пользователей
(`CreateUserAdmin` и схемы обновления профиля)

## Назначение

Нормализует необязательный адрес, чтобы сохранялся только чистый однострочный
текст. Пустой ввод или ввод из одних пробелов считается отсутствием адреса.

## Сигнатура

    validate_address(cls, address: str) -> str | None

**Возвращает:** нормализованный адрес.
**Исключение:** `PydanticCustomError`, возвращается как ошибка 422 для поля `address`.

## Шаги обработки

1. Нормализация пробелов: удаляются пробелы по краям, любая последовательность
   пробельных символов (пробелы, табуляции, переводы строк) заменяется одним
   пробелом.
2. Если ничего не осталось, возвращается `None`.
3. Проверяется длина нормализованного значения.
4. Значение отклоняется, если содержит управляющие символы.
5. Возвращается нормализованное значение.

## Правила валидации

| Правило | Значение |
|---|---|
| Наличие | Необязательное поле |
| Максимальная длина | 150 символов после нормализации (`ADDRESS_MAX_LENGTH`, соответствует колонке `String(150)`) |
| Пробелы | Сводятся к одиночным пробелам; результат — одна строка |
| Пустое значение или одни пробелы | Сохраняется как `NULL`, а не как пустая строка |
| Управляющие символы | Запрещены (например, `\x00`) |
| Остальные символы | Не ограничиваются: буквы любых алфавитов, цифры, знаки вроде `,` `/` `#` допустимы |

## Коды ошибок

| Код | Условие |
|---|---|
| `invalid_address_length` | Длина после нормализации больше 150. |
| `invalid_address_characters` | Содержит управляющий символ. |

## Примеры

| Ввод | Результат |
|---|---|
| `"   "` | `None` |
| `"  12  Main \n St  "` | Принято, возвращается `12 Main St` |
| `"Tashkent, Chilanzar 7, apt. 12/3"` | Принято |
| Адрес из 150 символов | Принято |
| Адрес из 151 символа | Отклонено, длина |
| `"Main St\x00"` | Отклонено, управляющий символ |

## Примечания по реализации

- Длина проверяется здесь, а не через `Field(max_length=150)`, потому что
  ограничение Field выполняется до нормализации и учитывало бы лишние пробелы.
  В схеме остаётся щедрый `max_length` (200) только как защита от слишком
  больших входных данных.
- Пустые строки превращаются в `None`, поэтому в колонке хранится либо
  настоящий адрес, либо `NULL`.
- Управляющие символы отклоняются, потому что PostgreSQL не может хранить `\x00`
  в текстовых колонках; без этой проверки такой ввод приводит к ошибке 500.
- Набор символов намеренно не ограничен, так как реальные адреса содержат
  много знаков и алфавитов.

## Ограничения

- Нет проверки того, что адрес реально существует.
- Переводы строк внутри адреса не сохраняются.

[Back to top / Наверх](#top)