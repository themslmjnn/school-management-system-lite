<a id="top"></a>

# Get my profile / Получить мой профиль

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Get my profile (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a logged-in user view **their own** profile details. The user is identified by their login, so there is no ID to enter.

## Who can use it

Any logged-in user with any role: system admin, director, teacher or student. Anyone who isn't logged in, or whose account is inactive, is refused.

A user can only see their own profile this way, never another person's.

## Input

No information is needed. The request only has to carry a valid login.

## Outcome

The user receives:

| Information |
|---|
| First name |
| Last name |
| Middle name (empty if none) |
| Date of birth |
| Home address (empty if none) |
| Phone number |
| Email address |
| Date and time the account was created |

The details don't include the user ID, role or account status, and never include a password or any other login secret.

## Successful flow

1. The system checks that the caller is logged in and the account isn't inactive.
2. It looks for a saved copy of the user's profile in the cache (Redis).
3. If a saved copy exists, it is returned right away and the profile isn't read from the database again.
4. If not, the profile is loaded from the database.
5. The details are returned and a copy is saved in the cache for 15 minutes.

The login check in step 1 always reads the database, even when the profile comes from the cache.

## Caching

- Saved copies live for **15 minutes**.
- Redis is optional and non-authoritative. If it is switched off or can't be reached, the request still works and reads from the database.
- Each user has a **separate cache entry**, which is also separate from the entries admins use to view users.
- A change to the profile details removes the saved copy, so users normally see fresh data (see the limitations below).
- Deactivating an account does **not** remove the saved copy. This is intentional: an inactive user is refused before the cache is read.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired, was revoked or is invalid | Refused (unauthorised) |
| Logged in, but the account is inactive | Refused (the account is inactive) |
| The user has sent too many requests too quickly (more than 10 in one minute) | Refused, and they must wait before trying again |
| An unexpected system problem | A general error, and no technical details are shown to the user |

No user data is changed in any case. The only thing this function writes is the saved copy in the cache (see Caching).

## Rules to be aware of

- Each user is limited to 10 requests per minute for this function. The limit is per user, so one user reaching it doesn't block the others.
- Requests answered from the cache count toward the limit too.

## Limitations and trade-offs

- **Cached details can be out of date for up to 15 minutes if Redis can't be reached during a change.** The saved copy is then not removed. The problem is only written to the server log, and the user is not told. The database always holds the correct data.
- **A read that overlaps a change can save old data.** If the profile is being read at the same moment it is updated, the old details can be saved after the copy was removed. They may be shown until that copy expires or another change removes it.
- **A saved copy in an outdated format can cause an error.** If a saved copy no longer matches the current format of the profile (for example, after an application update adds a new field), this function does not fall back to the database. It returns a general error until the saved copy expires or a profile change removes it. A saved copy that is not valid data at all is ignored, and the profile is read from the database.

These were accepted as limitations for the learning project.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Получить мой профиль (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет вошедшему в систему пользователю посмотреть данные **своего** профиля. Пользователь определяется по его входу в систему, поэтому вводить ID не нужно.

## Кто может использовать

Любой вошедший в систему пользователь с любой ролью: системный администратор, директор, учитель или ученик. Тем, кто не вошёл в систему, и тем, чей аккаунт неактивен, будет отказано.

Таким способом пользователь видит только свой профиль и никогда чужой.

## Входные данные

Никакая информация не требуется. Запрос должен лишь содержать действующий вход в систему.

## Выходные данные

Пользователь получает:

| Информация |
|---|
| Имя |
| Фамилия |
| Отчество, пусто, если не указано |
| Дата рождения |
| Домашний адрес, пусто, если не указан |
| Номер телефона |
| Адрес электронной почты |
| Дата и время создания аккаунта |

В ответ не входят ID пользователя, роль и статус аккаунта. Пароль и другие данные для входа в него никогда не попадают.

## Успешный сценарий

1. Система проверяет, что пользователь вошёл в систему и его аккаунт не является неактивным.
2. Система ищет в кэше (Redis) сохранённую копию профиля этого пользователя.
3. Если копия есть, она сразу возвращается, повторно профиль из базы данных не читается.
4. Если копии нет, профиль загружается из базы данных.
5. Данные возвращаются пользователю, а их копия сохраняется в кэше на 15 минут.

Проверка входа на шаге 1 всегда обращается к базе данных, даже когда профиль берётся из кэша.

## Кэширование

- Сохранённая копия хранится **15 минут**.
- Redis не обязателен. Если он выключен или недоступен, функция всё равно работает и берёт данные из базы.
- У каждого пользователя **своя запись (ключ) кэша**, отдельная и от записей, которые используются при просмотре пользователей администраторами.
- Изменение данных профиля удаляет сохранённую копию, поэтому пользователь обычно видит актуальные данные (см. ограничения ниже).
- Деактивация аккаунта сохранённую копию **не удаляет**. Так задумано: неактивный пользователь получает отказ ещё до чтения кэша.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк, отозван или недействителен | Отказ (не авторизован) |
| Пользователь вошёл, но его аккаунт неактивен | Отказ (аккаунт неактивен) |
| Пользователь отправил слишком много запросов за короткое время (более 10 за одну минуту) | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка, технические подробности пользователю не показываются |

Во всех случаях данные пользователей не изменяются. Единственное, что функция записывает, это сохранённая копия в кэше (см. раздел «Кэширование»).

## Правила, о которых стоит знать

- Каждый пользователь ограничен 10 запросами в минуту для этой функции. Ограничение действует для каждого пользователя отдельно, поэтому достижение лимита одним пользователем не блокирует остальных.
- Запросы, на которые ответ пришёл из кэша, тоже учитываются в этом лимите.

## Ограничения

- **Данные из кэша могут быть устаревшими до 15 минут, если во время изменения Redis недоступен.** Тогда сохранённая копия не удаляется. О проблеме остаётся только запись в журнале сервера, пользователю об этом не сообщается. В базе данных всегда лежат верные данные.
- **Чтение, совпавшее по времени с изменением, может сохранить старые данные.** Если профиль читается в тот же момент, когда его обновляют, старые данные могут записаться в кэш уже после удаления копии. Они могут показываться, пока срок хранения этой копии не истечёт или её не удалит следующее изменение.
- **Сохранённая копия в устаревшем формате может вызвать ошибку.** Если сохранённая копия больше не соответствует текущему формату профиля (например, после обновления приложения, которое добавило новое поле), функция не переключается на базу данных. Она возвращает общую ошибку, пока срок хранения копии не истечёт или её не удалит изменение профиля. Если сохранённая копия вообще не является корректными данными, она игнорируется, и профиль читается из базы.

Это принято как ограничения учебного проекта.

[К началу / Наверх](#top)