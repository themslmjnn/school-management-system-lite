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
    validate_first_name(firstname: str) -> str
    validate_last_name(lastname: str) -> str
    validate_middle_name(middlename: str) -> str | None

| Parameter | Description |
|---|---|
| `value` | Raw name submitted by the client. |
| `field` | `first_name`, `last_name` or `middle_name`. Used for the error code and message label. |

**Returns:** the normalized name.
**Raises:** `PydanticCustomError`, reported as a 422 error located at the field.

The three field functions call `validate_name` with their own field name. The
middle name is optional: `validate_middle_name` returns `None` for an empty or
whitespace-only value. A blank first or last name raises the length error.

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
| Letters per word | At least 2 in total; a hyphen or apostrophe needs at least 1 letter on each side |
| Separators inside a word | At most one hyphen (`-`) or straight apostrophe (`'`) per word, only between two letter groups, no spaces around it |
| Digits, other symbols | Not allowed |

## Error codes

| Code | Condition |
|---|---|
| `invalid_<field>_length` | Normalized length is outside 2-30. |
| `invalid_<field>_characters` | Structure or characters violate the rules. |

The length check runs first, so a single character or a value over 30
characters reports the length error, even if it also contains invalid
characters. The message starts with the field label, for example `Middle name`.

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
| `U'mar`, `Um-m`, `A-B` | Accepted, `U'Mar`, `Um-M`, `A-B` |
| `o'brien`, `D'Angelo` | Accepted, `O'Brien`, `D'Angelo` |
| empty or spaces only, middle name | Accepted, `None` |
| empty or spaces only, first or last name | Rejected, length |
| `U` | Rejected, length |
| 31+ characters | Rejected, length |
| `Umar Ali Name Extra` | Rejected, 4 words |
| `Umar - Ali`, `Umar -Ali`, `Umar- Ali`, `Umar ' Ali` | Rejected, spaces around a separator |
| `-Umarali`, `Umarali-`, `'Umarali`, `Umarali'` | Rejected, separator at an edge |
| `Umar--Ali`, `Umar''Ali` | Rejected, repeated separator |
| `U-mar-Ali`, `U'mar'Ali`, `U'mar-Ali` | Rejected, two separators in one word |
| `Um m`, `Umar A` | Rejected, a word under 2 letters |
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
- A word needs a letter on both sides of its optional separator, which also
  guarantees the 2-letter minimum.
- Each letter group is capitalized separately, so the letter after a hyphen or
  apostrophe is upper case.

## Limitations

- Capitalization is forced: `McDonald` becomes `Mcdonald`, and `van de Sarr`
  becomes `Van De Sarr`.
- Single-letter words (`A`, `J`), accented and non-English letters, and the
  typographic apostrophe (`’`) are not accepted.
- Names of more than three words, or with more than one hyphen or apostrophe in
  a word, are not accepted.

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
    validate_first_name(firstname: str) -> str
    validate_last_name(lastname: str) -> str
    validate_middle_name(middlename: str) -> str | None

| Параметр | Описание |
|---|---|
| `value` | Исходное имя, отправленное клиентом. |
| `field` | `first_name`, `last_name` или `middle_name`. Используется для кода ошибки и названия в сообщении. |

**Возвращает:** нормализованное имя.
**Исключение:** `PydanticCustomError`, возвращается как ошибка 422 для поля.

Три функции для полей вызывают `validate_name` с названием своего поля.
Отчество необязательно: для пустого значения или одних пробелов
`validate_middle_name` возвращает `None`. Пустые имя или фамилия вызывают
ошибку длины.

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
| Букв в слове | Не менее 2 всего; с каждой стороны дефиса или апострофа не менее 1 буквы |
| Разделители внутри слова | Не более одного дефиса (`-`) или прямого апострофа (`'`) на слово, только между двумя группами букв, без пробелов вокруг |
| Цифры и другие символы | Запрещены |

## Коды ошибок

| Код | Условие |
|---|---|
| `invalid_<field>_length` | Длина после нормализации вне диапазона 2-30. |
| `invalid_<field>_characters` | Структура или символы нарушают правила. |

Проверка длины выполняется первой, поэтому один символ или значение длиннее
30 символов возвращает ошибку длины, даже если в нём есть недопустимые
символы. Сообщение начинается с названия поля, например `Middle name`.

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
| `U'mar`, `Um-m`, `A-B` | Принято, `U'Mar`, `Um-M`, `A-B` |
| `o'brien`, `D'Angelo` | Принято, `O'Brien`, `D'Angelo` |
| Пустая строка или одни пробелы, отчество | Принято, `None` |
| Пустая строка или одни пробелы, имя или фамилия | Отклонено, длина |
| `U` | Отклонено, длина |
| 31+ символ | Отклонено, длина |
| `Umar Ali Name Extra` | Отклонено, 4 слова |
| `Umar - Ali`, `Umar -Ali`, `Umar- Ali`, `Umar ' Ali` | Отклонено, пробелы вокруг разделителя |
| `-Umarali`, `Umarali-`, `'Umarali`, `Umarali'` | Отклонено, разделитель на краю |
| `Umar--Ali`, `Umar''Ali` | Отклонено, повторяющийся разделитель |
| `U-mar-Ali`, `U'mar'Ali`, `U'mar-Ali` | Отклонено, два разделителя в одном слове |
| `Um m`, `Umar A` | Отклонено, в слове меньше 2 букв |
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
- С обеих сторон необязательного разделителя в слове нужна буква, это же
  гарантирует минимум в 2 буквы.
- Каждая группа букв приводится к нужному регистру отдельно, поэтому буква
  после дефиса или апострофа заглавная.

## Ограничения

- Регистр принудительный: `McDonald` становится `Mcdonald`, а `van de Sarr`
  становится `Van De Sarr`.
- Однобуквенные слова (`A`, `J`), не английские буквы, буквы с диакритикой и
  типографский апостроф (`’`) не принимаются.
- Имена из более чем трёх слов, а также с несколькими дефисами или
  апострофами в одном слове не принимаются.

[Back to top / Наверх](#top)