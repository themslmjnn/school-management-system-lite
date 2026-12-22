<a id="top"></a>

# Update my password / Изменить свой пароль

**Choose a language / Выберите язык:**

- [English](#english)
- [Русский](#russian)

---

<a id="english"></a>

# Update my password (English)

[Switch to Russian / Перейти на русский](#russian)

## What it does

Lets a logged-in user change their own password by confirming the current one and choosing a new one.

## Who can use it

Any logged-in user: system admins, directors, teachers, and students. Graduated, expelled, and withdrawn students can use it too. Inactive accounts and anyone not logged in are refused.

A user can only change their own password this way, never someone else's.

## Input

| Information | Required? |
|---|---|
| Current password | Yes |
| New password | Yes |

The system checks this information before changing anything:

- The new password must be 8 to 100 characters long and meet the password strength rules.
- The new password must differ from the current one.
- The current password can be no longer than 100 characters.

## Success flow

1. The system checks that the current password is correct.
2. The new password is saved.
3. All existing access tokens stop working, including the one used for this request. The user must log in again with the new password.
4. Any pending password reset link for the account is cancelled.
5. A notification that the password was changed is sent to the user's email address.

Nothing is returned apart from confirmation that the request succeeded.

Steps 2 to 4 happen together. If any of them fails, nothing is changed.

## Email delivery

The notification is sent in the background after the new password has been saved. If sending fails, the password change still stands. The email tells the user to contact their administrator if they did not make the change.

## Failure cases

| Situation | Result |
|---|---|
| Not logged in, or the login has expired or is invalid | Refused (unauthorised) |
| The account is inactive | Refused (unauthorised) |
| Required information is missing or too long | Refused, with a message saying which field is wrong |
| The new password is too short, too weak, or the same as the current one | Refused, with a message explaining the problem |
| The current password is wrong | Refused (incorrect current password) |
| The password was changed by another request while this one was being processed | Refused (incorrect current password) |
| The user has sent more than 5 requests in one minute | Refused, and they must wait before trying again |
| An unexpected system problem | A general error. Nothing is changed, and no technical details are shown to the user |

In every refused case, the password stays the same, the user stays logged in as before, and no email is sent.

## Rules to be aware of

- Each user is limited to 5 requests per minute. A request counts once it passes the login and input checks, even if it then fails (for example, a wrong current password).
- The limit is per user, so one user reaching it doesn't block others.

## Limitations and trade-offs

- **Older passwords can be reused.** The new password is compared only with the current one. The system keeps no password history.
- **The notification may not arrive.** The change is not undone if the email fails, so the user might not learn of a change they didn't make.

[Back to top / Наверх](#top)

---

<a id="russian"></a>

# Изменить свой пароль (Русский)

[Switch to English / Перейти на английский](#english)

## Что делает

Позволяет вошедшему в систему пользователю изменить свой пароль: для этого нужно подтвердить текущий пароль и задать новый.

## Кто может использовать

Любой вошедший в систему пользователь: системные администраторы, директора, учителя и ученики. Выпускники, отчисленные и выбывшие ученики тоже могут пользоваться этой функцией. Неактивным аккаунтам и тем, кто не вошёл в систему, будет отказано.

Таким способом пользователь может изменить только свой пароль, но не чужой.

## Входные данные

| Информация | Обязательно? |
|---|---|
| Текущий пароль | Да |
| Новый пароль | Да |

Перед изменением система проверяет введённые данные:

- Новый пароль должен содержать от 8 до 100 символов и соответствовать требованиям к надёжности.
- Новый пароль должен отличаться от текущего.
- Текущий пароль не может быть длиннее 100 символов.

## Успешный сценарий

1. Система проверяет, что текущий пароль указан верно.
2. Новый пароль сохраняется.
3. Все действующие токены доступа перестают работать, включая тот, с которым был отправлен запрос. Пользователю нужно снова войти с новым паролем.
4. Ожидающая ссылка для сброса пароля этого аккаунта, если она есть, отменяется.
5. На электронную почту пользователя отправляется уведомление об изменении пароля.

В ответ возвращается только подтверждение успешного выполнения, без данных.

Шаги 2–4 выполняются как единое целое. Если любой из них не удаётся, ничего не меняется.

## Отправка письма

Уведомление отправляется в фоновом режиме после сохранения нового пароля. Если отправить письмо не удаётся, изменение пароля остаётся в силе. В письме пользователю предлагается обратиться к администратору, если пароль менял не он.

## Ошибки

| Ситуация | Результат |
|---|---|
| Пользователь не вошёл в систему, либо вход истёк или недействителен | Отказ (требуется авторизация) |
| Аккаунт неактивен | Отказ (требуется авторизация) |
| Обязательные данные отсутствуют или слишком длинные | Отказ с сообщением о том, какое поле заполнено неверно |
| Новый пароль слишком короткий, слишком простой или совпадает с текущим | Отказ с объяснением проблемы |
| Текущий пароль указан неверно | Отказ (неверный текущий пароль) |
| Пока запрос обрабатывался, пароль был изменён другим запросом | Отказ (неверный текущий пароль) |
| Пользователь отправил более 5 запросов за одну минуту | Отказ, нужно подождать перед новой попыткой |
| Неожиданная системная проблема | Общая ошибка. Ничего не меняется, технические подробности пользователю не показываются |

Во всех случаях отказа пароль остаётся прежним, вход пользователя сохраняется, а письмо не отправляется.

## Правила, о которых стоит знать

- Каждый пользователь ограничен 5 запросами в минуту. Запрос учитывается, если он прошёл проверки входа и введённых данных, даже если затем завершился ошибкой (например, из-за неверного текущего пароля).
- Ограничение действует для каждого пользователя отдельно, поэтому достижение лимита одним пользователем не блокирует остальных.

## Ограничения

- **Старые пароли можно использовать повторно.** Новый пароль сравнивается только с текущим. История паролей не хранится.
- **Уведомление может не дойти.** Если письмо не отправилось, изменение не отменяется, поэтому пользователь может не узнать о смене пароля, которую он не совершал.

[Наверх / Back to top](#top)