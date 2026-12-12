# 05. JOIN: склейка таблиц

Данные почти никогда не лежат в одной таблице. `JOIN` — способ собрать из нескольких
таблиц одну плоскую, по которой уже можно считать.

## Идея

У тебя есть заказы (там `id_city`) и справочник городов (там `id_city` и `name_city`).
`JOIN` говорит: «для каждой строки заказа найди строку города с таким же `id_city`
и приклей её столбцы справа».

```sql
select   o.id_order
       , c.name_city
       , o.amt_payment
  from   skytaxi.order_list o
         join skytaxi.city_dict c
           on o.id_city = c.id_city;
```

- `o` и `c` — **алиасы** таблиц. Без них при двух таблицах с полем `id_city` будет
  «column reference is ambiguous».
- `on` — условие склейки. Это не фильтр! Он говорит, *как* сопоставлять строки.

::: note
Логически `JOIN` выполняется **до** `WHERE`. Поэтому `WHERE` уже работает с приклеенными
столбцами — в том числе может фильтровать по `name_city` из словаря.
:::

## Виды JOIN

```
INNER JOIN      только совпадения в обеих таблицах   (по умолчанию = join)
LEFT JOIN       все строки левой + совпадения справа (нет — NULL)
RIGHT JOIN      зеркально left
FULL JOIN       все строки обеих, где нет пары — NULL
CROSS JOIN     декартово произведение (каждая × каждая)
```

Картинка в голове:

```
A ∩ B       inner join
A           left join
A ∪ B       full join
A × B       cross join
```

`LEFT JOIN` — самый частый в аналитике. Логика: «покажи всех клиентов, и если у них были
покупки — их суммы; если не было — NULL». Именно так не теряют «нулевых» клиентов.

```sql
select   c.id_client
       , c.name
       , count(o.id_order)              as заказов
       , coalesce(sum(o.amt), 0)        as сумма
  from   skycinema.clients c
         left join skycinema.orders o on c.id_client = o.id_client
 group by c.id_client, c.name;
```

`count(o.id_order)` (а не `count(*)`) — чтобы у клиента без заказов было 0, а не 1.

## Главная ловушка: фильтр в WHERE убивает LEFT JOIN

```sql
-- ЗАДУМАНО: все клиенты, у которых есть покупки в июле
select c.id_client, o.id_order
  from skycinema.clients c
       left join skycinema.orders o on c.id_client = o.id_client
 where o.order_date >= '2021-07-01';        -- ← ломает left join
```

`where` отсекает строки, где `o.order_date is null`, — а это как раз клиенты без покупок.
`LEFT JOIN` превратился в `INNER`. Правильно — перенести условие в `ON`:

```sql
select c.id_client, o.id_order
  from skycinema.clients c
       left join skycinema.orders o
              on c.id_client = o.id_client
             and o.order_date >= '2021-07-01';   -- ← внутри ON
```

Разница: в `ON` условие решает, *кого приклеить* (остальные клиенты останутся с NULL);
в `WHERE` — *какие строки вообще оставить*.

::: trap
Правило-мнемоника: **условие на правую таблицу при `LEFT JOIN` — в `ON`. Условие на левую —
можно в `WHERE`.** Если сомневаешься — положи в `ON` и сравни результат.
:::

## Вторая ловушка: дубли

Если связь 1:N (один клиент — много заказов), то `join` размножит строку клиента.
Сумма `sum(o.amt)` при этом будет верной (каждый заказ один раз), а вот `sum(c.balance)`
задвоится — потому что баланс клиента повторится в каждой строке.

Проверка перед расчётом:

```sql
-- сколько строк было и сколько стало
select count(*) from skycinema.clients;            -- было, например, 1000
select count(*) from skycinema.clients c
       join skycinema.orders o on c.id_client = o.id_client;  -- стало 5000
```

Если стало больше — ты в режиме 1:N. Считай агрегаты по каждой таблице **до** соединения
(в подзапросе/CTE), либо группируй аккуратно.

::: tip
Универсальный приём: «схлопнуть» факты до нужного grain (уровня детализации) в CTE,
а потом джойнить. Ошибок становится в разы меньше.
:::

## JOIN по неравенству (range join)

Иногда ключа нет, а связь — по диапазону. Классика из курса: цена товара действовала
с даты по дату, а покупка произошла в какой-то момент.

```sql
select   m.id_user
       , m.purchase_date
       , m.price            as факт_цена
       , p.price            as цена_по_прайсу
  from   skygame.monetary m
         join skygame.log_prices p
           on m.id_item = p.id_item
          and m.purchase_date >= p.start_date
          and m.purchase_date <  coalesce(p.end_date, '2099-01-01');
```

Условие «попал в интервал» — два неравенства, а не одно. Это частая задача в курсовых:
«сравнить фактическую цену с прайсом на дату покупки».

::: warn
Range join может дать дубли, если интервалы в прайсе пересекаются. Перед расчётом проверь,
что для каждой покупки находится **ровно одна** строка прайса.
:::

## Self-join: таблица сама с собой

Нужен, когда сравниваешь строки внутри одной таблицы: «покажи каждую покупку и предыдущую
покупку этого же клиента».

```sql
select a.id_user, a.purchase_date as текущая, b.purchase_date as предыдущая
  from skycinema.client_sign_up a
       left join skycinema.client_sign_up b
              on a.id_user = b.id_user
             and b.purchase_date < a.purchase_date
```

Это работает, но даёт все предыдущие строки, а не одну. Чище — оконные функции
(`LAG`), см. [Оконные функции](07-window.html).

## USING и несколько джойнов

Если поле называется одинаково в обеих таблицах, можно короче:

```sql
from skytaxi.order_list o
     join skytaxi.city_dict using (id_city)
```

Три и более таблиц — просто цепочка:

```sql
from   skytaxi.order_list o
       left join skytaxi.city_dict   c on o.id_city   = c.id_city
       left join skytaxi.tariff_dict t on o.id_tariff = t.id_tariff
```

::: warn
Порядок джойнов влияет на результат при `LEFT JOIN`. Если сначала приджойнить словарь
тарифа внутренним `JOIN`, а потом город левым — потеря строк возможна на любом шаге.
Придерживайся правила: **сначала факты, потом словари, и все `LEFT`** — либо все `INNER`,
если потеря строк допустима и осознанна.
:::

## Проверь себя

::: task
**1.** В `clients` 1000 строк, в `orders` 5000, у каждого заказа есть клиент. Сколько строк
даст `clients join orders` и сколько `clients left join orders`?

<details><summary>Ответ</summary>
Оба — 5000 (при условии, что у каждого заказа есть клиент). Разница появится, если есть
клиенты без заказов: `left join` их сохранит и даст 5000 + число таких клиентов.
</details>
:::

::: task
**2.** Почему `left join ... where right.col is null` — это способ найти «кого нет справа»,
а `where right.col = 'x'` — уже нет?

<details><summary>Ответ</summary>
Первый оставляет строки, где совпадения не нашлось (NULL). Второй отсекает NULL и
превращает join в inner.
</details>
:::

::: task
**3.** Как проверить, что join не размножил строки?

<details><summary>Ответ</summary>
Сравнить `count(*)` до и после join по ключу, который должен быть уникальным
(например, `count(distinct id_client)` слева и `count(*)` справа).
</details>
:::
