# 06. Подзапросы, CTE и UNION

Когда ответ нельзя получить одним проходом, запрос вкладывают в запрос. Здесь три
инструмента: **подзапрос**, **CTE** (`WITH`) и **UNION**.

## Подзапрос в FROM («производная таблица»)

Самое частое: сначала посчитать агрегат, потом что-то с ним сделать.

```sql
select *
  from (
        select date_trunc('month', order_time) as month,
               sum(amt_payment)              as revenue
          from skytaxi.order_list
         group by month
       ) t
 order by month;
```

Внутренний запрос — это таблица, у которой обязательно должен быть алиас (`t`).
Без него PostgreSQL скажет «subquery in FROM must have an alias».

Именно так строятся скользящие средние: сначала месячный ряд, потом окно поверх него.

## Скалярный подзапрос

Возвращает ровно одно значение (одна строка, один столбец) — его можно ставить в `SELECT`,
`WHERE`, `HAVING` как обычное число.

```sql
select id_order, amt_payment
  from skytaxi.order_list
 where amt_payment > (select avg(amt_payment) from skytaxi.order_list);
```

Читается: «заказы дороже среднего чека». Если подзапрос вернёт больше одной строки —
ошибка «more than one row returned by a subquery».

## IN, EXISTS, NOT EXISTS

```sql
-- клиенты, у которых есть хотя бы одна покупка
select *
  from skycinema.clients c
 where exists (select 1
                 from skycinema.orders o
                where o.id_client = c.id_client);
```

`EXISTS` проверяет сам факт наличия строки и обычно быстрее `IN` на больших данных.
`NOT EXISTS` — предпочтительный способ сказать «кого нет», потому что `NOT IN` ломается
на NULL (см. [WHERE](03-where.html)).

```sql
-- клиенты без покупок
select *
  from skycinema.clients c
 where not exists (select 1
                     from skycinema.orders o
                    where o.id_client = c.id_client);
```

## Коррелированный подзапрос

Подзапрос, который ссылается на строку внешнего запроса (`c.id_client` выше), называется
**коррелированным**. Он выполняется как бы «для каждой строки снаружи». Это нормально,
но на больших таблицах может быть медленно — часто переписывается через `JOIN` + `GROUP BY`.

## CTE: WITH

CTE — это именованный подзапрос, вынесенный наверх. Читается сверху вниз, как сценарий.

```sql
with monthly as (
    select date_trunc('month', order_time) as month,
           sum(amt_payment)                as revenue
      from skytaxi.order_list
     group by month
)
select month,
       revenue,
       revenue - lag(revenue) over (order by month) as delta
  from monthly
 order by month;
```

Несколько CTE — через запятую:

```sql
with orders as (
    select * from skytaxi.order_list
     where order_time >= '2021-01-01'
),
by_city as (
    select id_city, count(*) as cnt, sum(amt_payment) as revenue
      from orders
     group by id_city
)
select c.name_city, b.cnt, b.revenue
  from by_city b
       join skytaxi.city_dict c on b.id_city = c.id_city
 order by b.revenue desc;
```

::: tip
`WITH` — не про производительность, а про **читаемость**. Правило: если запрос не влезает
в голову целиком, разбей его на CTE и назови каждый по смыслу (`base_orders`, `monthly`,
`with_prev`). Такой запрос можно защищать, не вспоминая, что где было.
:::

## UNION и UNION ALL

`UNION` склеивает результаты **по вертикали** (строки одного запроса + строки другого).
Столбцы должны совпадать по количеству и типам.

```sql
select 'trial' as segment, count(*) from skycinema.client_sign_up where is_trial
union all
select 'paid',            count(*) from skycinema.client_sign_up where not is_trial;
```

| | `UNION` | `UNION ALL` |
|---|---|---|
| дубли | удаляет | сохраняет |
| скорость | медленнее (сортировка) | быстрее |
| когда | нужно уникальное | почти всегда |

::: warn
`UNION` удаляет дубли **по всей строке**. Если ты склеиваешь «выручка по месяцам из двух
систем» и в обеих есть март с одинаковой суммой — одна строка исчезнет. Это не то, чего
ты хотел. По умолчанию — `union all`.
:::

## Типовой пайплайн курсового

Почти любой курсовой запрос — это лестница:

```
1. base     — сырые строки за нужный период, только нужные столбцы
2. joined   — приклеили словари, получили человеческие названия
3. agg      — сгруппировали до нужного уровня (месяц × сегмент)
4. window   — добавили сравнение с прошлым периодом / долю / ранг
5. final    — отсортировали, обрезали, переименовали
```

Каждый шаг — отдельный CTE. Такой запрос легко отлаживать: запускаешь по кусочку
(`select * from base limit 10`) и смотришь, где поехало.

::: note
Отладка CTE: закомментируй финальный `select` и поставь `select * from <последний_cte> limit 20`.
PostgreSQL выполняет только то, что нужно финальному запросу, поэтому «промежуточные»
результаты видны только так.
:::

## Проверь себя

::: task
**1.** Чем `union` отличается от `join`?

<details><summary>Ответ</summary>
`join` склеивает таблицы **по горизонтали** (добавляет столбцы по ключу), `union` —
**по вертикали** (добавляет строки). У них разные задачи.
</details>
:::

::: task
**2.** Почему `not in (select id from t)` может вернуть пустой результат, а `not exists` — нет?

<details><summary>Ответ</summary>
Если в подзапросе есть NULL, `x not in (..., NULL, ...)` даёт NULL вместо true, и ни одна
строка не проходит. `not exists` проверяет наличие строки и с NULL работает корректно.
</details>
:::

::: task
**3.** Зачем нужен алиас у подзапроса в `FROM`?

<details><summary>Ответ</summary>
Это обязательное требование синтаксиса: производная таблица должна иметь имя, чтобы к её
столбцам можно было обращаться.
</details>
:::
