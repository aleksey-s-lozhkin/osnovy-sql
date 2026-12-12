# 03. WHERE: фильтр и NULL

`WHERE` оставляет только те строки, для которых условие истинно. Звучит просто, но здесь
живут две самые дорогие ошибки аналитика: **неверная логика условий** и **NULL**.

## Сравнения

```sql
select *
  from skytaxi.order_list
 where amt_payment > 500;
```

Операторы: `=`, `<>` (или `!=`), `>`, `>=`, `<`, `<=`.
Строки сравниваются лексикографически, даты — хронологически.

```sql
where name_city = 'Казань'          -- строки в одинарных кавычках
where order_time >= '2021-07-01'    -- дата в ISO-формате
```

::: warn
Двойные кавычки в SQL — это **идентификатор** (имя столбца/таблицы), а не строка.
`where name_city = "Казань"` база попытается понять как «столбец с именем Казань»
и упадёт. Строки — только в одинарных кавычках.
:::

## AND, OR, NOT и приоритет

```sql
where name_city = 'Казань'
  and (amt_payment > 500 or is_trial = true)
```

`AND` связывает крепче `OR`. Поэтому

```sql
-- заказы в Казани ИЛИ в Тюмени, дороже 500
where name_city = 'Казань' or name_city = 'Тюмень' and amt_payment > 500
```

читается как «Казань (любые) ИЛИ (Тюмень и дороже 500)» — скорее всего не то, что хотели.
Скобки обязательны, когда смешиваешь `and`/`or`.

То же условие чище пишется через `IN`:

```sql
where name_city in ('Казань', 'Тюмень') and amt_payment > 500
```

## BETWEEN, IN, LIKE

```sql
-- диапазон, включительно с обеих сторон
where amt_payment between 100 and 500

-- перечисление
where id_tariff in (1, 3)

-- шаблон: % — любое количество символов, _ — ровно один
where name_city like 'К%'          -- начинается на К
where name_city ilike 'к%'         -- то же, но без учёта регистра (PostgreSQL)
where name_city like '_азань'      -- ровно 6 символов, второй — 'а'
```

::: trap
`between` с датами. `where order_time between '2021-07-01' and '2021-07-31'` **не включает**
заказы 31 июля после 00:00, потому что `'2021-07-31'` — это полночь. Надёжнее:

`where order_time >= '2021-07-01' and order_time < '2021-08-01'`
:::

## NULL — это не ноль и не пустая строка

`NULL` — «значение неизвестно». Поэтому:

- `null = null` → **не true**, а `NULL` (неизвестно, равны ли два неизвестных);
- `null <> 5` → тоже `NULL`;
- `where поле = null` не вернёт **ничего**. Только `is null` / `is not null`.

```sql
where partner is null          -- партнёра нет
where partner is not null
```

Логика здесь трёхзначная: `true`, `false`, `NULL`. И `WHERE` оставляет только `true`.
`NULL` ведёт себя как «нет».

::: trap
**`NOT IN` + NULL = пустой результат.** Если в подзапросе есть хотя бы один `NULL`,
`where id not in (select id from t)` не вернёт ни одной строки. Причина: `id <> NULL`
даёт `NULL`, а не `true`. Лечится `NOT EXISTS` или `not in (... where id is not null)`.
:::

::: trap
**`COUNT(поле)` не считает NULL.** `count(*)` считает строки, `count(partner)` — только
непустые значения. Отсюда «всего 1000 заказов, а с партнёром — 400» — это не баг.
:::

## COALESCE и NULLIF

```sql
-- первое не-NULL значение; NULL → 0
select coalesce(partner, 'без партнёра') as partner
  from skycinema.client_sign_up;

-- NULLIF(a, b): NULL, если a = b. Классика — защита от деления на ноль
select sum(amt) / nullif(count(*), 0) as avg_check
  from skytaxi.order_list;
```

## Фильтр по датам — рабочий шаблон

Почти в любом курсовом нужен «период». Держи под рукой:

```sql
where order_time >= '2021-07-01'
  and order_time <  '2021-08-01'          -- весь июль, без ловушки с 31-м числом

-- или через date_trunc, если фильтр по месяцу
where date_trunc('month', order_time) = '2021-07-01'
```

Второй вариант читается лучше, но **не использует индекс** (функция от столбца).
На учебных объёмах это неважно, в проде — важно.

## Порядок и читаемость

`WHERE` пишут «лесенкой», по одному условию на строку:

```sql
select   id_order, order_time, amt_payment
  from   skytaxi.order_list
 where   order_time >= '2021-07-01'
   and   order_time <  '2021-08-01'
   and   amt_payment > 0
 order by order_time;
```

Такой запрос можно читать глазами и защищать на созвоне. Это и есть главный критерий
«хороший SQL».

## Проверь себя

::: task
**1.** Сколько строк вернёт `select * from t where x <> 5`, если в таблице 10 строк,
из них 3 с `x = 5` и 2 с `x is null`?

<details><summary>Ответ</summary>
Пять строк. Отсеются 3 строки с пятёркой и 2 с NULL (сравнение с NULL даёт NULL, а не true).
</details>
:::

::: task
**2.** Почему `where order_time between '2021-07-01' and '2021-07-31'` теряет часть июля?

<details><summary>Ответ</summary>
Потому что `'2021-07-31'` приводится к `2021-07-31 00:00:00`, и всё, что позже этой
полуночи, в диапазон не попадает. Правильно — `< '2021-08-01'`.
</details>
:::

::: task
**3.** Как посчитать заказы без партнёра?

<details><summary>Ответ</summary>
`select count(*) from ... where partner is null;` — не `= null`.
</details>
:::
