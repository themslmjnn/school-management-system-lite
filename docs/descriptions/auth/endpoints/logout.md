<a id="top"></a>

# Logout / Выход из системы

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Logout (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Signs a user out of the school system. The access token the user was signed in with stops working immediately.

## Who can use it

Any signed-in user: system admin, director, teacher, or student. Anyone not signed in is refused, and so are inactive accounts.

## Input

| Information | Required? |
|---|---|
| A valid access token | Yes |

Nothing else is sent. The system identifies the user and their session from the token.

## Success flow

1. The system checks that the access token is valid and belongs to the user's current session.
2. The session's token version is increased by one, so tokens issued with the old version are no longer accepted.
3. The change is saved, and the logout is recorded in the application log with the user and session identifiers.
4. An empty response confirms the logout.

To use the system again, the user must log in.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the access token has expired or is invalid | Refused (unauthorised) |
| The token was already used to log out, or a newer login has replaced it | Refused (unauthorised) |
| The account is inactive | Refused (account inactive) |
| An unexpected system problem | A general error. The session is left unchanged, and no technical details are shown to the user |

## Rules to be aware of

- Logout takes no input, so there is nothing to fill in or validate.
- Logout has no request limit of its own.
- The session record is kept. Only its token version changes.

## Limitations and trade-offs

- **One login at a time.** Each user has a single session. Logging in on another device replaces the current login, so a user can't stay signed in on two devices at once. This is intentional.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Выход из системы (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Завершает работу пользователя в школьной системе. Токен доступа, с которым пользователь вошёл, сразу перестаёт действовать.

## Кто может использовать

Любой вошедший в систему пользователь: системный администратор, директор, учитель или ученик. Тем, кто не вошёл в систему, будет отказано, как и неактивным аккаунтам.

## Входные данные

| Информация | Обязательно? |
|---|---|
| Действительный токен доступа | Да |

Больше ничего не передаётся. Система определяет пользователя и его сессию по токену.

## Успешный сценарий

1. Система проверяет, что токен доступа действителен и относится к текущей сессии пользователя.
2. Версия токена в сессии увеличивается на единицу, поэтому токены со старой версией больше не принимаются.
3. Изменение сохраняется, а выход записывается в журнал приложения с идентификаторами пользователя и сессии.
4. Пустой ответ подтверждает выход.

Чтобы снова пользоваться системой, нужно войти заново.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо токен доступа истёк или недействителен | Отказ (требуется авторизация) |
| По этому токену уже выполнен выход, или его заменил более новый вход | Отказ (требуется авторизация) |
| Аккаунт неактивен | Отказ (аккаунт неактивен) |
| Неожиданная системная проблема | Общая ошибка. Сессия остаётся без изменений, технические подробности пользователю не показываются |

## Правила, о которых стоит знать

- Выход не принимает входных данных, поэтому заполнять и проверять нечего.
- У выхода нет собственного ограничения на количество запросов.
- Запись сессии сохраняется. Меняется только версия токена.

## Ограничения

- **Только один вход одновременно.** У каждого пользователя одна сессия. Вход на другом устройстве заменяет текущий, поэтому нельзя оставаться в системе на двух устройствах сразу. Так задумано.

[Back to top / Наверх](#top)