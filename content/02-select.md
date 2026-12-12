# 02. SELECT: что и откуда

`SELECT` — это «какие столбцы показать», `FROM` — «из какой таблицы». Всё остальное
в запросе — уточнения: что отфильтровать, как сгруппировать, как отсортировать.

## Скелет запроса

```sql
select   столбцы
  from   схема.таблица
 where   условие на строки
 group by столбцы группировки
having   условие на группы
 order by сортировка
 limit   сколько строк;
```

Порядок **написания** и порядок **выполнения** не совпадают — и это причина половины
непонятных ошибок. Движок идёт так:

```
FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT
```

Отсюда два следствия, которые надо запомнить навсегда:

- алиас, объявленный в `SELECT`, **не виден** в `WHERE` (там ещё не было `SELECT`);
- алиас виден в `ORDER BY` (он выполняется после `SELECT`).

::: note
Порядок выполнения — не формальность. Именно из него растёт правило «оконную функцию
нельзя фильтровать в `WHERE`, нужен подзапрос или CTE». Подробно — в главе
[Оконные функции](07-window.html).
:::

## Столбцы, звёздочка и алиасы

```sql
select *
  from skytaxi.order_list
 limit 5;
```

`*` — «все столбцы». Удобно для первого знакомства с таблицей, но плохо в рабочем запросе:
тянет лишнее, ломается при изменении схемы и мешает читать результат. В сдаваемых работах
перечисляй столбцы явно.

Алиас переименовывает столбец в результате. Два равноправных способа:

```sql
select order_time as дата_заказа,
       amt_payment as сумма
  from skytaxi.order_list;

-- без as — тоже работает, но с as читается лучше
select order_time дата_заказа from skytaxi.order_list;
```

Кириллические алиасы в кавычках (`as "Сумма заказа"`) допустимы, но в SQL принято
`snake_case` латиницей. Для отчёта в Excel — можно и по-русски, для кода — нет.

## Выражения прямо в SELECT

В `SELECT` можно считать: арифметика, склейка строк, функции.

```sql
select id_order,
       amt_payment,
       amt_payment * 0.1                as комиссия,
       amt_payment - amt_payment * 0.1  as к_выплате
  from skytaxi.order_list;
```

```sql
select name_city || ', ' || name_tariff as город_тариф
  from skytaxi.city_dict
       cross join skytaxi.tariff_dict;
```

`||` — конкатенация строк в PostgreSQL (в MySQL это `concat()`).

::: warn
Деление целых чисел в PostgreSQL — целочисленное: `5 / 2 = 2`, а не `2.5`. Если нужна
дробь, приведи одно из чисел: `5::numeric / 2` или `5 * 1.0 / 2`. Это очень частая причина
«средний чек получился 0».
:::

## DISTINCT: уникальные значения

```sql
select distinct name_city
  from skytaxi.city_dict;
```

`distinct` применяется ко **всей строке** результата, а не к одному столбцу. Поэтому

```sql
select distinct id_city, name_tariff from skytaxi.order_list;
```

даст уникальные **пары** (город, тариф), а не «уникальные города и уникальные тарифы».

Если нужно «сколько уникальных клиентов» — это не `distinct`, а `count(distinct поле)`
(см. [Агрегация](04-agg.html)).

::: trap
`select distinct ... order by поле_которого_нет_в_select` — ошибка. При `distinct`
сортировать можно только по тому, что попало в результат.
:::

## ORDER BY: сортировка

```sql
select id_order, amt_payment, order_time
  from skytaxi.order_list
 order by amt_payment desc, order_time asc;
```

- `asc` — по возрастанию (по умолчанию), `desc` — по убыванию;
- можно сортировать по нескольким полям: первое решает, второе — при равенстве;
- можно по алиасу из `SELECT` или по номеру столбца (`order by 2`), но номер — зло:
  добавил столбец в `SELECT` — и сортировка поехала;
- `NULL` в PostgreSQL при `asc` идут **в конце**, при `desc` — **в начале**
  (в отличие от Oracle/MySQL, где наоборот). Управляется явно:
  `order by поле asc nulls first`.

::: note
Без `ORDER BY` порядок строк **не гарантирован** вообще. Даже если сейчас данные
возвращаются «по порядку вставки», после любого `join`, параллельного плана или
переиндексации он может измениться. Если порядок важен — сортируй явно.
:::

## LIMIT: первые N строк

```sql
select *
  from skytaxi.order_list
 order by order_time desc
 limit 10;          -- последние 10 заказов
```

`limit` без `order by` — лотерея: «первые 10» из какого порядка?

Есть ещё `offset`:

```sql
select * from skytaxi.order_list
 order by order_time
 limit 10 offset 20;   -- пропустить 20, взять следующие 10
```

Для пагинации это работает, но на больших данных медленно. В аналитике `offset`
почти не нужен.

## Как выглядит нормальный запрос

Плохо:

```sql
select * from skytaxi.order_list
```

Хорошо:

```sql
select   id_order
       , order_time
       , amt_payment
  from   skytaxi.order_list
 where   order_time >= '2021-07-01'
 order by order_time
 limit   100;
```

Разница не в синтаксисе, а в том, что второй запрос отвечает на конкретный вопрос.
Правило: **перед тем как писать, сформулируй вопрос словами**. «Дай мне 100 заказов
с июля, по порядку» — уже почти готовый `SQL`.

## Проверь себя

::: task
**1.** Почему запрос `select name_city as city from skytaxi.city_dict where city = 'Казань'`
не выполнится?

<details><summary>Ответ</summary>
Потому что `WHERE` выполняется раньше `SELECT`, и алиас `city` в этот момент ещё не
существует. Нужно `where name_city = 'Казань'`. А вот `order by city` сработает.
</details>
:::

::: task
**2.** Что вернёт `select distinct id_city, id_tariff from skytaxi.order_list`?

<details><summary>Ответ</summary>
Уникальные комбинации «город + тариф», которые встречаются в заказах. Не список городов
и не список тарифов.
</details>
:::

::: task
**3.** Как достать 5 самых дорогих заказов, и почему без `order by` это не сработает?

<details><summary>Ответ</summary>
`select * from skytaxi.order_list order by amt_payment desc limit 5;`
Без `order by` база вправе вернуть любые 5 строк — «самые дорогие» она не знает.
</details>
:::
