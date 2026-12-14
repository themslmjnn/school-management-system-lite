<a id="top"></a>

# Names validator

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Names validator (English)

[Switch to Russian / Перейти на русский](#russian)

**Module:** `users/utils/validators.py`
**Used by:** `validate_first_name`, `validate_last_name`, `validate_middle_name`

## Purpose

Validates and normalizes a name part (first, last, or middle name) so that
stored names are clean, single-line, and consistently capitalized.

## Signature

    validate_name(value: str, field: str) -> str

| Parameter | Description |
|---|---|
| `value` | Raw name submitted by the client. |
| `field` | `first_name`, `last_name` or `middle_name`. Used for the error code and message label. |

**Returns:** the normalized name.
**Raises:** `PydanticCustomError`, reported as a 422 error located at the field.

## Processing steps

1. Trim the ends and collapse any whitespace run into one space.
2. Check the total length.
3. Check the structure against the allowed pattern.
4. Capitalize each letter group (first letter upper case, the rest lower case).

## Validation rules

| Rule | Value |
|---|---|
| Length | 2-30 characters in total, spaces and separators included |
| Letters | English only (A-Z, a-z) |
| Words | 1 to 3, separated by exactly one space |
| Letters per group | At least 2, including the parts before and after a hyphen or apostrophe |
| Separators inside a word | At most one hyphen (`-`) or straight apostrophe (`'`) per word, only between two letter groups, no spaces around it |
| Digits, other symbols | Not allowed |

## Error codes

| Code | Condition |
|---|---|
| `invalid_<field>_length` | Normalized length is outside 2-30. |
| `invalid_<field>_characters` | Structure or characters violate the rules. |

The length check runs first, so an empty value, a single letter, or a value
over 30 characters reports the length error.

## Examples

| Input | Result |
|---|---|
| `umar`, `UMAR`, `UmAr` | Accepted, `Umar` |
| `  Umar   Ali  `, `Umar<TAB>Ali` | Accepted, `Umar Ali` |
| `Umar Ali Name` | Accepted |
| `umar-ali` | Accepted, `Umar-Ali` |
| `Umar'Ali` | Accepted |
| `Umar-Ali Smith-Jones` | Accepted (one separator per word) |
| `Um` | Accepted |
| `LessThanThirtyOneNames` | Accepted, `Lessthanthirtyonenames` |
| empty, spaces only, `U` | Rejected, length |
| 31+ characters | Rejected, length |
| `Umar Ali Name Extra` | Rejected, 4 words |
| `Umar - Ali`, `Umar -Ali`, `Umar- Ali`, `Umar ' Ali` | Rejected, spaces around a separator |
| `-Umarali`, `Umarali-`, `'Umarali`, `Umarali'` | Rejected, separator at an edge |
| `Umar--Ali`, `Umar''Ali` | Rejected, repeated separator |
| `U-mar-Ali`, `U'mar'Ali`, `U'mar-Ali` | Rejected, two separators in one word |
| `U'mar`, `Um-m`, `Um m`, `Umar A` | Rejected, a letter group under 2 letters |
| `O'Brien`, `D'Angelo` | Rejected, a letter group under 2 letters |
| `Umar’Ali`, `Umar—Ali` | Rejected, not a straight apostrophe or hyphen |
| `Умарали`, `Ùmäřáľ` | Rejected, non-English letters |
| `123Umarali`, `Umar123ali`, `Umarali123` | Rejected, digits |
| `Umar_Ali`, `~!@#$%Umarali` | Rejected, symbols |

## Design notes

- Length is validated here, not with `Field(min_length=...)`, because Field
  constraints run before normalization. The schema keeps only a generous
  `max_length` as an input-size guard.
- Forced capitalization keeps stored names consistent for search and display.
- The 30-character limit matches the `String(30)` column, so no value can
  overflow it.
- The "2 letters per group" rule is applied to each letter group, which keeps
  the pattern simple.

## Limitations

- Names with a one-letter prefix, such as `O'Brien` and `D'Angelo`, cannot be
  registered.
- Capitalization is forced: `McDonald` becomes `Mcdonald`, and `van de Sarr`
  becomes `Van De Sarr`.
- Single-letter words (`A`, `J`), accented and non-English letters, and the
  typographic apostrophe (`’`) are not accepted.
- Names of more than three words are not accepted.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Names validator (Русский)

[Switch to English / Перейти на английский](#english)

**Модуль:** `users/utils/validators.py`
**Используется в:** `validate_first_name`, `validate_last_name`, `validate_middle_name`

## Назначение

Проверяет и нормализует часть имени (имя, фамилию или отчество), чтобы
сохранялись чистые однострочные имена с единообразным регистром.

## Сигнатура

    validate_name(value: str, field: str) -> str

| Параметр | Описание |
|---|---|
| `value` | Исходное имя, отправленное клиентом. |
| `field` | `first_name`, `last_name` или `middle_name`. Используется для кода ошибки и названия в сообщении. |

**Возвращает:** нормализованное имя.
**Исключение:** `PydanticCustomError`, возвращается как ошибка 422 для поля.

## Шаги обработки

1. Удаляются пробелы по краям, любая последовательность пробельных символов
   заменяется одним пробелом.
2. Проверяется общая длина.
3. Проверяется структура по допустимому шаблону.
4. Каждая группа букв приводится к виду «первая заглавная, остальные строчные».

## Правила валидации

| Правило | Значение |
|---|---|
| Длина | 2-30 символов всего, включая пробелы и разделители |
| Буквы | Только английские (A-Z, a-z) |
| Слова | От 1 до 3, разделены ровно одним пробелом |
| Букв в группе | Не менее 2, включая части до и после дефиса или апострофа |
| Разделители внутри слова | Не более одного дефиса (`-`) или прямого апострофа (`'`) на слово, только между двумя группами букв, без пробелов вокруг |
| Цифры и другие символы | Запрещены |

## Коды ошибок

| Код | Условие |
|---|---|
| `invalid_<field>_length` | Длина после нормализации вне диапазона 2-30. |
| `invalid_<field>_characters` | Структура или символы нарушают правила. |

Проверка длины выполняется первой, поэтому пустое значение, одна буква или
значение длиннее 30 символов возвращает ошибку длины.

## Примеры

| Ввод | Результат |
|---|---|
| `umar`, `UMAR`, `UmAr` | Принято, `Umar` |
| `  Umar   Ali  `, `Umar<TAB>Ali` | Принято, `Umar Ali` |
| `Umar Ali Name` | Принято |
| `umar-ali` | Принято, `Umar-Ali` |
| `Umar'Ali` | Принято |
| `Umar-Ali Smith-Jones` | Принято (один разделитель на слово) |
| `Um` | Принято |
| `LessThanThirtyOneNames` | Принято, `Lessthanthirtyonenames` |
| Пустая строка, одни пробелы, `U` | Отклонено, длина |
| 31+ символ | Отклонено, длина |
| `Umar Ali Name Extra` | Отклонено, 4 слова |
| `Umar - Ali`, `Umar -Ali`, `Umar- Ali`, `Umar ' Ali` | Отклонено, пробелы вокруг разделителя |
| `-Umarali`, `Umarali-`, `'Umarali`, `Umarali'` | Отклонено, разделитель на краю |
| `Umar--Ali`, `Umar''Ali` | Отклонено, повторяющийся разделитель |
| `U-mar-Ali`, `U'mar'Ali`, `U'mar-Ali` | Отклонено, два разделителя в одном слове |
| `U'mar`, `Um-m`, `Um m`, `Umar A` | Отклонено, в группе меньше 2 букв |
| `O'Brien`, `D'Angelo` | Отклонено, в группе меньше 2 букв |
| `Umar’Ali`, `Umar—Ali` | Отклонено, не прямой апостроф и не дефис |
| `Умарали`, `Ùmäřáľ` | Отклонено, не английские буквы |
| `123Umarali`, `Umar123ali`, `Umarali123` | Отклонено, цифры |
| `Umar_Ali`, `~!@#$%Umarali` | Отклонено, символы |

## Примечания по реализации

- Длина проверяется здесь, а не через `Field(min_length=...)`, потому что
  ограничения Field выполняются до нормализации. В схеме остаётся только
  щедрый `max_length` как защита от слишком больших данных.
- Принудительный регистр делает сохранённые имена единообразными для поиска и
  отображения.
- Лимит 30 символов соответствует колонке `String(30)`, поэтому значение не
  может её превысить.
- Правило «2 буквы в группе» применяется к каждой группе букв, это
  упрощает шаблон.

## Ограничения

- Имена с однобуквенным префиксом, например `O'Brien` и `D'Angelo`, нельзя
  зарегистрировать.
- Регистр принудительный: `McDonald` становится `Mcdonald`, а `van de Sarr`
  становится `Van De Sarr`.
- Однобуквенные слова (`A`, `J`), не английские буквы, буквы с диакритикой и
  типографский апостроф (`’`) не принимаются.
- Имена из более чем трёх слов не принимаются.

[Back to top / Наверх](#top)