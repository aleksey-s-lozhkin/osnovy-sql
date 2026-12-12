# 11. Практика с ответами

Двенадцать задач на схемах курса — от простого к сложному. Сначала пробуй сам,
потом открывай ответ. Если ответ совпал, но логика была другой — это тоже нормально,
SQL редко имеет единственно правильную запись.

## Данные

```sql
-- skytaxi.order_list
--   id_order, id_city, id_tariff, order_time (timestamp), amt_payment (numeric)
-- skytaxi.city_dict
--   id_city, name_city
-- skytaxi.tariff_dict
--   id_tariff, name_tariff

-- skycinema.client_sign_up
--   user_id, purchase_id, debit_kind, is_trial (bool),
--   date_purchase (date), amt_payment (numeric), partner (text)
```

## Задачи

::: task
**1.** Сколько всего заказов в `skytaxi.order_list`?
:::

<details><summary>Ответ</summary>

```sql
select count(*) as orders from skytaxi.order_list;
```

</details>

::: task
**2.** Выведи 10 самых дорогих заказов с названием города.
:::

<details><summary>Ответ</summary>

```sql
select   o.id_order, c.name_city, o.amt_payment
  from   skytaxi.order_list o
         join skytaxi.city_dict c on o.id_city = c.id_city
 order by o.amt_payment desc
 limit   10;
```

</details>

::: task
**3.** Сколько заказов и какая выручка по каждому городу? Отсортируй по выручке.
:::

<details><summary>Ответ</summary>

```sql
select   c.name_city
       , count(*)         as orders
       , sum(o.amt_payment) as revenue
  from   skytaxi.order_list o
         join skytaxi.city_dict c on o.id_city = c.id_city
 group by c.name_city
 order by revenue desc;
```

</details>

::: task
**4.** Какая доля (в %) приходится на каждый тариф?
:::

<details><summary>Ответ</summary>

```sql
select   t.name_tariff
       , count(*) as cnt
       , round(100.0 * count(*) / sum(count(*)) over (), 1) as share_pct
  from   skytaxi.order_list o
         join skytaxi.tariff_dict t on o.id_tariff = t.id_tariff
 group by t.name_tariff
 order by share_pct desc;
```

`sum(count(*)) over ()` — сумма по уже сгруппированным строкам.

</details>

::: task
**5.** Средний чек по месяцам за 2021 год.
:::

<details><summary>Ответ</summary>

```sql
select   date_trunc('month', order_time) as month
       , round(avg(amt_payment), 2)      as avg_check
  from   skytaxi.order_list
 where   order_time >= '2021-01-01'
   and   order_time <  '2022-01-01'
 group by month
 order by month;
```

</details>

::: task
**6.** Города, где средний чек выше 500.
:::

<details><summary>Ответ</summary>

```sql
select   c.name_city, round(avg(o.amt_payment), 2) as avg_check
  from   skytaxi.order_list o
         join skytaxi.city_dict c on o.id_city = c.id_city
 group by c.name_city
having   avg(o.amt_payment) > 500
 order by avg_check desc;
```

</details>

::: task
**7.** Для каждого клиента `skycinema` — дата первой покупки.
:::

<details><summary>Ответ</summary>

```sql
select   user_id
       , min(date_purchase) as first_purchase
  from   skycinema.client_sign_up
 group by user_id;
```

Или через окно (если нужна вся строка):

```sql
with n as (
    select *, row_number() over (partition by user_id
                                 order by date_purchase) as rn
      from skycinema.client_sign_up
)
select user_id, date_purchase, amt_payment
  from n where rn = 1;
```

</details>

::: task
**8.** Сколько клиентов сделали больше одной покупки?
:::

<details><summary>Ответ</summary>

```sql
select count(*) as repeat_clients
  from (
        select user_id
          from skycinema.client_sign_up
         group by user_id
        having count(*) > 1
       ) t;
```

</details>

::: task
**9.** Выручка по месяцам и изменение к предыдущему месяцу.
:::

<details><summary>Ответ</summary>

```sql
with m as (
    select date_trunc('month', date_purchase) as month,
           sum(amt_payment)                   as revenue
      from skycinema.client_sign_up
     group by month
)
select month,
       revenue,
       revenue - lag(revenue) over (order by month)               as delta,
       round(100.0 * (revenue - lag(revenue) over (order by month))
             / nullif(lag(revenue) over (order by month), 0), 1)  as growth_pct
  from m
 order by month;
```

`nullif` защищает от деления на ноль, если в прошлом месяце выручки не было.

</details>

::: task
**10.** Доля триалов по месяцам.
:::

<details><summary>Ответ</summary>

```sql
select   date_trunc('month', date_purchase) as month
       , count(*)                                  as total
       , count(*) filter (where is_trial)          as trials
       , round(100.0 * count(*) filter (where is_trial) / count(*), 1) as trial_pct
  from   skycinema.client_sign_up
 group by month
 order by month;
```

</details>

::: task
**11.** Для каждого клиента — сколько дней прошло между первой и второй покупкой.
:::

<details><summary>Ответ</summary>

```sql
with n as (
    select   user_id
           , date_purchase
           , row_number() over (partition by user_id
                                order by date_purchase) as rn
      from   skycinema.client_sign_up
)
select   a.user_id
       , b.date_purchase - a.date_purchase as days_to_second
  from   n a
         join n b on a.user_id = b.user_id and a.rn = 1 and b.rn = 2;
```

В PostgreSQL разность двух `date` — целое число дней.

</details>

::: task
**12.** Партнёры, у которых доля триалов выше 50% и больше 20 покупок.
:::

<details><summary>Ответ</summary>

```sql
select   partner
       , count(*)                                  as purchases
       , round(100.0 * count(*) filter (where is_trial) / count(*), 1) as trial_pct
  from   skycinema.client_sign_up
 where   partner is not null
 group by partner
having   count(*) > 20
     and count(*) filter (where is_trial)::numeric / count(*) > 0.5
 order by trial_pct desc;
```

Обрати внимание: `having` может ссылаться на агрегаты повторно — алиас `trial_pct`
там ещё не виден.

</details>

## Что дальше

Если все двенадцать решаются без подглядывания — база закрыта, можно идти в
[план курсового](12-course.html). Если нет — вернись в ту главу, где было неуверенно:
это быстрее, чем решать вслепую.
