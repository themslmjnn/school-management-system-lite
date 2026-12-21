<a id="top"></a>

# Password validator

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Password validator (English)

[Switch to Russian / Перейти на русский](#russian)

**Module:** `auth/utils/validators.py`  
**Used by:** the new-password field validators in the auth schemas (account activation, password reset and password change)

## Purpose

Checks that a new password meets the length and character requirements. The password is never changed: no trimming and no normalization.

## Signature

    validate_password(password: str) -> str

**Returns:** `password` unchanged.  
**Raises:** `PydanticCustomError`, reported as a 422 error located at the field.

## Processing steps

The checks run in this order, and only the first failure is reported.

1. Minimum length, counted in characters.
2. Maximum length, counted in UTF-8 bytes.
3. At least one uppercase English letter.
4. At least one lowercase English letter.
5. At least one digit.
6. At least one special character.

## Validation rules

| Rule | Value |
|---|---|
| Minimum length | 8 characters (`PASSWORD_MIN_LENGTH`) |
| Maximum length | 72 bytes in UTF-8 (`PASSWORD_MAX_BYTES`) |
| Uppercase letter | At least one of `A-Z` |
| Lowercase letter | At least one of `a-z` |
| Digit | At least one of `0-9` |
| Special character | At least one character that is not `A-Z`, `a-z` or `0-9`, including a space, a non-English letter or an emoji |
| Spaces | Allowed anywhere, including the ends |

## Error codes

| Code | Condition |
|---|---|
| `invalid_password_length` | Shorter than 8 characters or longer than 72 bytes. The message says which. |
| `password_no_uppercase` | No uppercase English letter. |
| `password_no_lowercase` | No lowercase English letter. |
| `password_no_digit` | No digit from 0 to 9. |
| `password_no_special_character` | Only English letters and digits. |

## Examples

| Input | Result |
|---|---|
| `Abcdefg1!` | Accepted |
| `ABCDEFG1!` | Rejected, no lowercase English letter |
| `Abc defg1` | Accepted, the space is the special character |
| `Abcdefg1é` | Accepted, `é` is the special character |
| `  Abcdefg1  ` | Accepted, spaces are kept |
| empty, `Aa1!` | Rejected, length |
| `Aa1` followed by 36 `é` | Rejected, length (39 characters but 75 bytes) |
| `abcdefg1!`, `Жbcdefg1!` | Rejected, no uppercase English letter |
| `Abcdefgh!` | Rejected, no digit |
| `Abcdefg12` | Rejected, no special character |

## Design notes

- The maximum is measured in bytes because bcrypt uses at most 72 bytes of a password. An English letter takes 1 byte, other characters take 2 to 4.
- Uppercase letters and digits are checked against ASCII only, so look-alike characters such as `²` do not count as digits.
- The password is not trimmed, because spaces are a valid part of it.

## Limitations

- Common passwords such as `Password1!` are accepted.
- The password is not compared with the user's name, email or old password.
- Control characters, such as a tab, are accepted and count as special.
- There is no Unicode normalization: the same visible character typed in two different forms gives two different passwords.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Password validator (Русский)

[Switch to English / Перейти на английский](#english)

**Модуль:** `auth/utils/validators.py`  
**Используется в:** валидаторах поля нового пароля в схемах auth (активация аккаунта, сброс и смена пароля)

## Назначение

Проверяет, что новый пароль соответствует требованиям к длине и символам. Пароль не изменяется: пробелы не обрезаются, нормализация не выполняется.

## Сигнатура

    validate_password(password: str) -> str

**Возвращает:** `password` без изменений.  
**Исключение:** `PydanticCustomError`, возвращается как ошибка 422 для поля.

## Шаги обработки

Проверки выполняются в этом порядке, сообщается только первая ошибка.

1. Минимальная длина в символах.
2. Максимальная длина в байтах UTF-8.
3. Хотя бы одна заглавная английская буква.
4. Хотя бы одна строчная английская буква.
5. Хотя бы одна цифра.
6. Хотя бы один специальный символ.

## Правила валидации

| Правило | Значение |
|---|---|
| Минимальная длина | 8 символов (`PASSWORD_MIN_LENGTH`) |
| Максимальная длина | 72 байта в UTF-8 (`PASSWORD_MAX_BYTES`) |
| Заглавная буква | Хотя бы одна из `A-Z` |
| Строчная буква | Хотя бы одна из `a-z` |
| Цифра | Хотя бы одна из `0-9` |
| Специальный символ | Хотя бы один символ не из `A-Z`, `a-z`, `0-9`, в том числе пробел, неанглийская буква или эмодзи |
| Пробелы | Разрешены везде, включая начало и конец |

## Коды ошибок

| Код | Условие |
|---|---|
| `invalid_password_length` | Короче 8 символов или длиннее 72 байт. Сообщение уточняет, что именно. |
| `password_no_uppercase` | Нет заглавной английской буквы. |
| `password_no_lowercase` | Нет строчной английской буквы. |
| `password_no_digit` | Нет цифры от 0 до 9. |
| `password_no_special_character` | Только английские буквы и цифры. |

## Примеры

| Ввод | Результат |
|---|---|
| `Abcdefg1!` | Принято |
| `ABCDEFG1!` | Отклонено, нет строчной английской буквы |
| `Abc defg1` | Принято, специальный символ — пробел |
| `Abcdefg1é` | Принято, специальный символ — `é` |
| `  Abcdefg1  ` | Принято, пробелы сохраняются |
| Пустая строка, `Aa1!` | Отклонено, длина |
| `Aa1` и 36 символов `é` | Отклонено, длина (39 символов, но 75 байт) |
| `abcdefg1!`, `Жbcdefg1!` | Отклонено, нет заглавной английской буквы |
| `Abcdefgh!` | Отклонено, нет цифры |
| `Abcdefg12` | Отклонено, нет специального символа |

## Примечания по реализации

- Максимум измеряется в байтах, потому что bcrypt использует не более 72 байт пароля. Английская буква занимает 1 байт, другие символы — от 2 до 4.
- Заглавные буквы и цифры проверяются только по ASCII, поэтому похожие символы, например `²`, не считаются цифрами.
- Пароль не обрезается, потому что пробелы являются его допустимой частью.

## Ограничения

- Распространённые пароли, например `Password1!`, принимаются.
- Пароль не сравнивается с именем, email пользователя или старым паролем.
- Управляющие символы, например табуляция, принимаются и считаются специальными.
- Нормализация Unicode не выполняется: один и тот же видимый символ, введённый в двух разных формах, даёт два разных пароля.

[Back to top / Наверх](#top)