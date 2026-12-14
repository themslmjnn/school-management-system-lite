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

1. Trim whitespace and convert to lowercase.
2. Check the length of the normalized value.
3. Check the whole value against the allowed pattern.
4. Return the normalized value.

## Validation rules

| Rule | Value |
|---|---|
| Maximum length | 50 characters, measured after normalization (`EMAIL_MAX_LENGTH`, matches the `String(50)` column) |
| `@` sign | Exactly one |
| Name part (before `@`) | English letters, digits, `_` and `.`; must not start or end with `.`; no consecutive dots |
| Domain part (after `@`) | Labels of English letters, digits and hyphens separated by dots; a label must not start or end with a hyphen |
| Domain ending | At least one dot; the last label is 2 or more English letters |
| Other symbols | Not allowed (`+`, `-` in the name part, spaces, non-English letters) |

## Error code

| Code | Condition |
|---|---|
| `invalid_email` | The email is too long or violates any format rule above. |

## Examples

| Input | Result |
|---|---|
| `anna_ivanova@my-school.edu` | Accepted |
| `a.b@x.com` | Accepted |
| `A@X.COM` | Accepted, returned as `a@x.com` |
| `  a@x.com  ` | Accepted, returned as `a@x.com` |
| `a@@x.com` | Rejected, two `@` |
| `a..b@x.com`, `.a@x.com`, `a.@x.com` | Rejected, misplaced dots |
| `a@x..com`, `a@-x.com`, `a@x.com.` | Rejected, invalid domain |
| `a@x`, `a@x.c` | Rejected, no valid domain ending |
| `user+tag@x.com`, `user-name@x.com` | Rejected, symbol not allowed in the name part |
| `анна@x.com` | Rejected, non-English letters |
| 51-character email | Rejected, length |

## Design notes

- The input is lowercased before matching, so the pattern only lists lowercase
  letters and the stored value is canonical.
- The length is checked after trimming, so stray whitespace cannot cause a
  false rejection. The schema keeps a generous `max_length` as an input-size
  guard.
- The rules are deliberately stricter than the email standard (RFC 5322) in the
  name part. Hyphens are allowed only in the domain.
- The address is also used to deliver the activation link, so the format check
  prevents accounts that can never be activated because of a malformed address.
- The check proves only that the format is valid, not that the mailbox exists.

## Limitations

- Addresses with `+` or `-` in the name part, quoted names, IP-address domains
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

1. Удаляются пробелы по краям, значение приводится к нижнему регистру.
2. Проверяется длина нормализованного значения.
3. Всё значение целиком проверяется по допустимому шаблону.
4. Возвращается нормализованное значение.

## Правила валидации

| Правило | Значение |
|---|---|
| Максимальная длина | 50 символов после нормализации (`EMAIL_MAX_LENGTH`, соответствует колонке `String(50)`) |
| Знак `@` | Ровно один |
| Часть до `@` | Английские буквы, цифры, `_` и `.`; не может начинаться и заканчиваться на `.`; точки подряд запрещены |
| Часть после `@` (домен) | Метки из английских букв, цифр и дефисов, разделённые точками; метка не может начинаться или заканчиваться дефисом |
| Окончание домена | Минимум одна точка; последняя метка состоит из 2 и более английских букв |
| Другие символы | Запрещены (`+`, `-` в части до `@`, пробелы, неанглийские буквы) |

## Код ошибки

| Код | Условие |
|---|---|
| `invalid_email` | Email слишком длинный или нарушает любое правило формата выше. |

## Примеры

| Ввод | Результат |
|---|---|
| `anna_ivanova@my-school.edu` | Принято |
| `a.b@x.com` | Принято |
| `A@X.COM` | Принято, возвращается `a@x.com` |
| `  a@x.com  ` | Принято, возвращается `a@x.com` |
| `a@@x.com` | Отклонено, два `@` |
| `a..b@x.com`, `.a@x.com`, `a.@x.com` | Отклонено, неверное расположение точек |
| `a@x..com`, `a@-x.com`, `a@x.com.` | Отклонено, неверный домен |
| `a@x`, `a@x.c` | Отклонено, нет корректного окончания домена |
| `user+tag@x.com`, `user-name@x.com` | Отклонено, символ не разрешён в части до `@` |
| `анна@x.com` | Отклонено, неанглийские буквы |
| Email из 51 символа | Отклонено, длина |

## Примечания по реализации

- Значение приводится к нижнему регистру до проверки, поэтому шаблон содержит
  только строчные буквы, а сохраняемое значение каноническое.
- Длина проверяется после удаления пробелов по краям, поэтому лишние пробелы не
  приводят к ложному отказу. В схеме остаётся щедрый `max_length` как защита от
  слишком больших данных.
- Правила намеренно строже стандарта (RFC 5322) в части до `@`. Дефис
  разрешён только в домене.
- Адрес используется для доставки ссылки активации, поэтому проверка формата
  не позволяет создать аккаунт, который невозможно активировать из-за
  некорректного адреса.
- Проверка подтверждает только корректность формата, но не существование
  почтового ящика.

## Ограничения

- Адреса с `+` или `-` в части до `@`, адреса в кавычках, домены в виде
  IP-адреса и интернационализированные (неанглийские) адреса отклоняются.
- Окончания доменов с цифрами или дефисами (например, punycode) отклоняются.
- Существование почтового ящика не проверяется.

[Back to top / Наверх](#top)