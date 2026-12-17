<a id="top"></a>

# Email validator

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Email validator (English)

[Switch to Russian / Перейти на русский](#russian)

**Module:** `users/utils/validators.py`
**Used by:** the `email` field validator in the user schemas
(`CreateUserAdmin` and the email-update schema)

## Purpose

Validates an email address and normalizes it to lowercase with surrounding
whitespace removed. The normalized value is what is stored, so the unique
constraint on `users.email` treats `Anna@School.com` and `anna@school.com` as
the same address.

## Signature

    validate_email(email: str) -> str

**Returns:** the normalized email.
**Raises:** `PydanticCustomError` with code `invalid_email`, reported as a 422
error located at the field.

## Processing steps

1. Trim leading and trailing whitespace.
2. Check the length of the trimmed value.
3. Reject any non-ASCII character. This runs before lowercasing.
4. Check the lowercased value against the allowed pattern.
5. Return the lowercased value.

## Validation rules

| Rule | Value |
|---|---|
| Maximum length | 50 characters, measured after normalization (`EMAIL_MAX_LENGTH`, matches the `String(50)` column) |
| `@` sign | Exactly one |
| Name part (before `@`) | English letters, digits, `_`, `.` and `-`; must not start or end with `.` or `-`; no two of `.` and `-` in a row |
| Domain part (after `@`) | Labels of English letters, digits and hyphens separated by dots; a label must not start or end with a hyphen |
| Domain ending | At least one dot; the last label is 2 or more English letters |
| Other characters | Not allowed (for example `+`, inner spaces, non-English letters) |

## Error code

| Code | Condition |
|---|---|
| `invalid_email` | The email is too long or violates any format rule above. |

Both cases share one code. The message tells a length error from a format error.

## Examples

| Input | Result |
|---|---|
| `anna_ivanova@my-school.edu` | Accepted |
| `a.b@x.com`, `user-name@x.com`, `a__b@x.com` | Accepted |
| `a@123.com` | Accepted |
| `A@X.COM` | Accepted, returned as `a@x.com` |
| `  a@x.com  ` | Accepted, returned as `a@x.com` |
| `a@@x.com` | Rejected, two `@` |
| `a..b@x.com`, `.a@x.com`, `a.@x.com` | Rejected, misplaced dots |
| `a--b@x.com`, `a.-b@x.com`, `-a@x.com`, `a-@x.com` | Rejected, misplaced hyphens |
| `a@x..com`, `a@-x.com`, `a@x.com.` | Rejected, invalid domain |
| `a@x`, `a@x.c` | Rejected, no valid domain ending |
| `user+tag@x.com` | Rejected, symbol not allowed in the name part |
| `анна@x.com` | Rejected, non-English letters |
| 51-character email | Rejected, length |

## Design notes

- The input is lowercased before matching, so the pattern only lists lowercase
  letters and the stored value is canonical.
- The ASCII check looks at the value before lowercasing, because some non-ASCII
  characters, such as the Kelvin sign, lowercase to English letters.
- The validator checks the length after trimming. `CreateUserAdmin` also sets
  `max_length=50` on the raw value, so a long address with surrounding spaces can
  be rejected by the schema before this validator runs.
- The rules are deliberately stricter than the email standard (RFC 5322) in the
  name part.
- The address is also used to deliver the activation link, so the format check
  prevents accounts that can never be activated because of a malformed address.
- The check proves only that the format is valid, not that the mailbox exists.

## Limitations

- Addresses with `+` in the name part, quoted names, IP-address domains
  and internationalized (non-English) addresses are rejected.
- Domain endings containing digits or hyphens (for example punycode) are rejected.
- Mailbox existence is not verified.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Email validator (Русский)

[Switch to English / Перейти на английский](#english)

**Модуль:** `users/utils/validators.py`
**Используется в:** валидаторе поля `email` в схемах пользователей
(`CreateUserAdmin` и схема изменения email)

## Назначение

Проверяет адрес электронной почты и приводит его к нижнему регистру без
пробелов по краям. Именно это значение сохраняется в базе, поэтому уникальное
ограничение `users.email` считает `Anna@School.com` и `anna@school.com` одним и
тем же адресом.

## Сигнатура

    validate_email(email: str) -> str

**Возвращает:** нормализованный email.
**Исключение:** `PydanticCustomError` с кодом `invalid_email`, возвращается как
ошибка 422 для поля.

## Шаги обработки

1. Удаляются пробельные символы по краям.
2. Проверяется длина обрезанного значения.
3. Отклоняются любые не-ASCII символы. Проверка выполняется до приведения к
   нижнему регистру.
4. Значение в нижнем регистре проверяется по допустимому шаблону.
5. Возвращается значение в нижнем регистре.

## Правила валидации

| Правило | Значение |
|---|---|
| Максимальная длина | 50 символов после нормализации (`EMAIL_MAX_LENGTH`, соответствует колонке `String(50)`) |
| Знак `@` | Ровно один |
| Часть до `@` | Английские буквы, цифры, `_`, `.` и `-`; не может начинаться и заканчиваться на `.` или `-`; нельзя ставить подряд два знака из `.` и `-` |
| Часть после `@` (домен) | Метки из английских букв, цифр и дефисов, разделённые точками; метка не может начинаться или заканчиваться дефисом |
| Окончание домена | Минимум одна точка; последняя метка состоит из 2 и более английских букв |
| Другие символы | Запрещены (например, `+`, пробелы внутри, неанглийские буквы) |

## Код ошибки

| Код | Условие |
|---|---|
| `invalid_email` | Email слишком длинный или нарушает любое правило формата выше. |

В обоих случаях код один. Ошибки длины и формата различаются по сообщению.

## Примеры

| Ввод | Результат |
|---|---|
| `anna_ivanova@my-school.edu` | Принято |
| `a.b@x.com`, `user-name@x.com`, `a__b@x.com` | Принято |
| `a@123.com` | Принято |
| `A@X.COM` | Принято, возвращается `a@x.com` |
| `  a@x.com  ` | Принято, возвращается `a@x.com` |
| `a@@x.com` | Отклонено, два `@` |
| `a..b@x.com`, `.a@x.com`, `a.@x.com` | Отклонено, неверное расположение точек |
| `a--b@x.com`, `a.-b@x.com`, `-a@x.com`, `a-@x.com` | Отклонено, неверное расположение дефисов |
| `a@x..com`, `a@-x.com`, `a@x.com.` | Отклонено, неверный домен |
| `a@x`, `a@x.c` | Отклонено, нет корректного окончания домена |
| `user+tag@x.com` | Отклонено, символ не разрешён в части до `@` |
| `анна@x.com` | Отклонено, неанглийские буквы |
| Email из 51 символа | Отклонено, длина |

## Примечания по реализации

- Значение приводится к нижнему регистру до проверки, поэтому шаблон содержит
  только строчные буквы, а сохраняемое значение каноническое.
- Проверка ASCII выполняется до приведения к нижнему регистру, потому что
  некоторые не-ASCII символы, например знак Кельвина, превращаются в английские
  буквы.
- Валидатор проверяет длину после удаления пробелов по краям. В `CreateUserAdmin`
  также задан `max_length=50` для исходного значения, поэтому длинный адрес с
  пробелами по краям может быть отклонён схемой ещё до этого валидатора.
- Правила намеренно строже стандарта (RFC 5322) в части до `@`.
- Адрес используется для доставки ссылки активации, поэтому проверка формата
  не позволяет создать аккаунт, который невозможно активировать из-за
  некорректного адреса.
- Проверка подтверждает только корректность формата, но не существование
  почтового ящика.

## Ограничения

- Адреса с `+` в части до `@`, адреса в кавычках, домены в виде
  IP-адреса и интернационализированные (неанглийские) адреса отклоняются.
- Окончания доменов с цифрами или дефисами (например, punycode) отклоняются.
- Существование почтового ящика не проверяется.

[Back to top / Наверх](#top)