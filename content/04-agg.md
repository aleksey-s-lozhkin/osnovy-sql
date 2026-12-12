# 04. Агрегация и GROUP BY

Агрегация отвечает на вопросы «сколько», «на какую сумму», «в среднем». Это самая
используемая вещь в аналитике: 80% курсовых запросов — это `GROUP BY` с парой агрегатов.

## Пять агрегатных функций

```sql
select count(*)          as заказов,
       sum(amt_payment)  as выручка,
       avg(amt_payment)  as средний_чек,
       min(amt_payment)  as минимум,
       max(amt_payment)  as максимум
  from skytaxi.order_list;
```

Все они «схлопывают» много строк в одну. Без `GROUP BY` — вся таблица в одну строку.

::: warn
`avg` игнорирует NULL: `avg` по `(10, NULL, 20)` = 15, а не 10. Если NULL должен считаться
нулём — `avg(coalesce(x, 0))`. Это меняет смысл метрики, поэтому решай осознанно.
:::

## COUNT: три разных вопроса

| Запись | Что считает |
|---|---|
| `count(*)` | все строки, включая те, где все поля NULL |
| `count(поле)` | только строки, где `поле is not null` |
| `count(distinct поле)` | уникальные непустые значения |

```sql
select count(*)                    as всего_заказов,
       count(partner)              as с_партнёром,
       count(distinct partner)     as разных_партнёров,
       count(distinct id_client)   as разных_клиентов
  from skycinema.client_sign_up;
```

Именно `count(distinct ...)` отвечает на «сколько у нас уникальных клиентов» — не `distinct`
в `SELECT` (он вернёт список, а не число).

## GROUP BY: агрегат по группам

```sql
select   name_city
       , count(*)         as заказов
       , sum(amt_payment) as выручка
  from   skytaxi.order_list o
         left join skytaxi.city_dict c on o.id_city = c.id_city
 group by name_city
 order by выручка desc;
```

Правило, которое надо выучить как таблицу умножения:

::: note
В `SELECT` при `GROUP BY` могут быть **только** столбцы из `GROUP BY` и агрегатные функции.
Всё остальное — ошибка «column must appear in the GROUP BY clause».
:::

Почему: после группировки от строки остаётся группа. Если ты просишь `amt_payment` без
агрегата, база не знает, *какое из* значений группы показать. Это не придирка, а защита
от бессмысленного результата.

```sql
-- ошибка
select name_city, amt_payment, count(*)
  from ...
 group by name_city;

-- правильно: либо в группировку, либо в агрегат
select name_city, sum(amt_payment), count(*)
  from ...
 group by name_city;
```

## Группировка по нескольким полям

```sql
select   name_city, name_tariff, count(*) as cnt
  from   skytaxi.order_list o
         left join skytaxi.city_dict   c on o.id_city   = c.id_city
         left join skytaxi.tariff_dict t on o.id_tariff = t.id_tariff
 group by name_city, name_tariff
 order by name_city, cnt desc;
```

Это уже «срез»: город × тариф. Количество строк в результате = число **непустых комбинаций**,
которые реально встречаются в данных.

::: tip
Для дат почти всегда группируют по месяцу, а не по дню:
`group by date_trunc('month', order_time)`. Функция возвращает начало месяца — сортировка
и группировка работают как надо.
:::

## HAVING: фильтр по группам

`WHERE` фильтрует **строки до** группировки. `HAVING` — **группы после**.

```sql
select   name_city, count(*) as заказов
  from   skytaxi.order_list o
         left join skytaxi.city_dict c on o.id_city = c.id_city
 group by name_city
having   count(*) > 300
 order by заказов desc;
```

::: trap
`where count(*) > 300` — ошибка: агрегат нельзя использовать в `WHERE`, потому что
`WHERE` выполняется до `GROUP BY`. Только `HAVING`.
:::

Обратное тоже верно: то, что можно отфильтровать в `WHERE`, лучше фильтровать там —
меньше строк пойдёт в группировку.

## Логика выполнения целиком

```
FROM        → какие таблицы и как склеены
WHERE       → отсекли строки
GROUP BY    → собрали группы
HAVING      → отсекли группы
SELECT      → посчитали выражения и агрегаты, дали алиасы
ORDER BY    → отсортировали (алиасы уже видны)
LIMIT       → обрезали
```

Держи эту схему в голове — она объясняет 90% сообщений об ошибках.

## FILTER: условный агрегат

Вместо «два запроса и склейка» — один:

```sql
select count(*)                                      as всего,
       count(*) filter (where is_trial)              as триалов,
       count(*) filter (where not is_trial)          as платных
  from skycinema.client_sign_up;
```

`filter (where ...)` — синтаксис PostgreSQL (аналог `sum(case when ... then 1 else 0 end)`
в других базах). Очень выручает в курсовых: «доля X среди всех».

## NULL в группировке

`GROUP BY` собирает все NULL в отдельную группу. Если это не нужно — отфильтруй заранее
`where поле is not null`. И помни: `count(поле)` в такой группе даст 0, а `count(*)` — число
строк. Это может выглядеть странно в отчёте.

## Проверь себя

::: task
**1.** Чем `where` отличается от `having`? Приведи пример, где нужен именно `having`.

<details><summary>Ответ</summary>
`where` фильтрует строки до группировки, `having` — уже посчитанные группы. Пример:
«города, где больше 300 заказов» — количество заказов известно только после `GROUP BY`,
поэтому условие идёт в `having`.
</details>
:::

::: task
**2.** В таблице 100 строк, в 30 из них `partner is null`. Что вернут
`count(*)`, `count(partner)`, `count(distinct partner)`?

<details><summary>Ответ</summary>
`count(*)` = 100, `count(partner)` = 70, `count(distinct partner)` = число различных
непустых партнёров (≤ 70, зависит от данных).
</details>
:::

::: task
**3.** Как посчитать долю триалов в процентах за один запрос?

<details><summary>Ответ</summary>
```sql
select round(100.0 * count(*) filter (where is_trial) / count(*), 1) as доля_триалов
  from skycinema.client_sign_up;
```
`100.0` нужен, чтобы деление было дробным, а не целочисленным.
</details>
:::
