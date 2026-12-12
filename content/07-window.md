# 07. Оконные функции

Оконные функции — главный «взрослый» инструмент SQL и главная тема курсовых. Идея одна:
**посчитать агрегат, не схлопывая строки**. Каждая строка остаётся на месте, а рядом
появляется новое поле с результатом «по окну».

## Проблема, которую они решают

`GROUP BY` превращает 100 строк в 5. А если нужно в каждой из 100 строк видеть и свой
заказ, и сумму по городу? Через `GROUP BY` пришлось бы джойнить агрегат обратно.

```sql
-- так: 100 строк + агрегат рядом
select   id_order
       , name_city
       , amt_payment
       , sum(amt_payment) over (partition by name_city) as revenue_city
  from   skytaxi.order_list o
         left join skytaxi.city_dict c on o.id_city = c.id_city;
```

В результате столько же строк, сколько в исходной таблице, и в каждой — выручка её города.

::: note
Ключевое отличие от `GROUP BY`: **окно не меняет структуру таблицы**. `GROUP BY` —
«свернуть и потерять детали», окно — «добавить колонку с контекстом».
:::

## Анатомия OVER

```sql
функция(аргументы) over (
    partition by столбцы   -- на какие группы делим (необязательно)
    order by столбцы       -- порядок внутри группы (необязательно)
    rows between ...       -- границы окна (необязательно)
)
```

Читается: «для каждой строки возьми группу, определяемую `partition by`, упорядочи внутри
неё по `order by`, и посчитай функцию по строкам в границах».

Три уровня:

| Запись | Смысл |
|---|---|
| `over ()` | всё множество строк |
| `over (partition by city)` | в пределах города |
| `over (partition by city order by dt)` | в пределах города, накопительно по дате |

## Агрегаты в окне

```sql
select   id_order
       , count(*) over ()                                as всего_заказов
       , count(*) over (partition by id_city)            as заказов_в_городе
       , count(*) over (partition by id_city, id_tariff) as в_городе_по_тарифу
  from skytaxi.order_list;
```

Числа в каждой строке повторяются — это нормально и именно этого мы хотели.
Так же работают `sum`, `avg`, `min`, `max`, `stddev`.

Классическая задача «доля от целого»:

```sql
select   name_city
       , name_tariff
       , count(*) as cnt
       , round(100.0 * count(*) / sum(count(*)) over (), 1) as доля_проц
  from   skytaxi.order_list o
         left join skytaxi.city_dict   c on o.id_city   = c.id_city
         left join skytaxi.tariff_dict t on o.id_tariff = t.id_tariff
 group by name_city, name_tariff;
```

Здесь `sum(count(*)) over ()` — сумма уже посчитанных групп по всем группам. Выглядит
странно, но работает: агрегат внутри окна считается поверх результата `GROUP BY`.

## Ранжирование: ROW_NUMBER, RANK, DENSE_RANK

```sql
select id_user,
       purchase_date,
       row_number() over (partition by id_user order by purchase_date) as n,
       rank()       over (partition by id_user order by purchase_date) as rnk,
       dense_rank() over (partition by id_user order by purchase_date) as drnk
  from skycinema.client_sign_up;
```

| Функция | При равных значениях |
|---|---|
| `row_number()` | 1, 2, 3 — всегда уникальные номера |
| `rank()` | 1, 1, 3 — с пропусками после ничьей |
| `dense_rank()` | 1, 1, 2 — без пропусков |

::: tip
«Первая покупка клиента» — это `row_number() = 1` внутри клиента, отсортированного по дате.
«Первый по сумме в городе» — `row_number() over (partition by city order by amt desc) = 1`.
Половина задач на окна — это «возьми первую/последнюю строку в группе».
:::

## LAG и LEAD: соседние строки

`lag(x)` — значение `x` в **предыдущей** строке, `lead(x)` — в следующей.
Второй аргумент — на сколько строк сдвинуться (по умолчанию 1), третий — что вернуть,
если строки нет.

```sql
select   month
       , revenue
       , lag(revenue) over (order by month)                     as prev_month
       , revenue - lag(revenue) over (order by month)            as delta
       , round(100.0 * (revenue - lag(revenue) over (order by month))
               / lag(revenue) over (order by month), 1)          as рост_проц
  from   monthly
 order by month;
```

Это стандартный способ считать «месяц к месяцу» (`MoM`) и «год к году» (`YoY`, `lag(..., 12)`).

::: warn
`lag` смотрит на **предыдущую строку результата**, а не на «предыдущий календарный месяц».
Если месяц пропущен (нет продаж) — предыдущей строкой окажется два месяца назад, и рост
посчитается неверно. Для честного `MoM` нужен непрерывный календарь: `generate_series`
или left join со справочником месяцев.
:::

## Оконная функция не видна в WHERE

```sql
-- ОШИБКА
select id_user, row_number() over (partition by id_user order by dt) as rn
  from skycinema.client_sign_up
 where rn = 1;
```

Причина — порядок выполнения: `WHERE` идёт **до** `SELECT`, а окно считается на этапе
`SELECT`. Нужен промежуточный слой:

```sql
with numbered as (
    select id_user, purchase_date,
           row_number() over (partition by id_user order by purchase_date) as rn
      from skycinema.client_sign_up
)
select * from numbered where rn = 1;
```

::: trap
Та же ошибка с агрегатами: `where count(*) > 5` не работает — нужен `having`.
Запомни правило: **`WHERE` не знает про вычисленные в `SELECT` значения.**
:::

## PARTITION BY vs GROUP BY

| | `GROUP BY` | `OVER (PARTITION BY ...)` |
|---|---|---|
| строк в результате | по числу групп | столько же, сколько было |
| детали строк | потеряны | сохранены |
| где фильтровать | `HAVING` | внешний запрос |
| типичная задача | сводка | «агрегат рядом со строкой» |

## Проверь себя

::: task
**1.** Чем `row_number` отличается от `rank`?

<details><summary>Ответ</summary>
При одинаковых значениях `row_number` даёт разные номера (1, 2, 3), `rank` — одинаковые
с пропуском (1, 1, 3), `dense_rank` — одинаковые без пропуска (1, 1, 2).
</details>
:::

::: task
**2.** Как в одном запросе получить и сумму по городу, и сумму по всей таблице в каждой строке?

<details><summary>Ответ</summary>
`sum(x) over (partition by city)` и `sum(x) over ()` — две оконные функции в одном `SELECT`.
</details>
:::

::: task
**3.** Почему `select ..., row_number() over (...) as rn ... where rn = 1` не работает?

<details><summary>Ответ</summary>
`WHERE` выполняется до `SELECT`, алиас `rn` там ещё не существует. Нужен подзапрос или CTE,
а фильтр — снаружи.
</details>
:::
