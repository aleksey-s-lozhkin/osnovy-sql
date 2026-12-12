# 09. Даты, строки, CASE

Мелочи, на которых спотыкаются в курсовых: неверный формат даты, целочисленное деление,
NULL в `CASE`, «строка вместо даты».

## Даты

### Приведение типов

Если дата лежит в `text` (в учебных схемах бывает), её надо привести:

```sql
select date_loan::date                 -- text → date
  from skybank.late_collection_clients;

select cast(date_loan as date)         -- то же самое
```

`::тип` — короткая запись `cast`. Работает и в обратную сторону: `123::text`.

### date_trunc: обрезать до месяца

```sql
select date_trunc('month', order_time)  -- 2021-07-23 19:24 → 2021-07-01 00:00
  from skytaxi.order_list;
```

Второй аргумент может быть `'day'`, `'week'`, `'month'`, `'quarter'`, `'year'`.
Это стандартный способ группировать по месяцам.

### extract / date_part

```sql
select extract(year  from order_time) as год,
       extract(month from order_time) as месяц,
       extract(dow   from order_time) as день_недели,   -- 0 = воскресенье
       extract(quarter from order_time) as квартал
  from skytaxi.order_list;
```

`date_part('month', order_time)` — то же самое, только возвращает `double`.

### Арифметика дат

```sql
select order_time + interval '7 days'      as плюс_неделя,
       order_time - interval '1 month'     as минус_месяц,
       '2021-08-01'::date - '2021-07-01'::date as дней_между   -- 31
```

Разница двух `date` — целое число дней. Разница `timestamp` — `interval`.

```sql
select age('2023-03-01'::date, '2022-01-15'::date);   -- '1 year 1 mon 14 days'
```

`age()` удобен для «возраста клиента» и «сколько месяцев с регистрации».

### Форматирование

```sql
select to_char(order_time, 'YYYY-MM')     as месяц,
       to_char(order_time, 'DD.MM.YYYY')  as дата
  from skytaxi.order_list;
```

::: trap
`to_char` возвращает **текст**. Если отсортировать по такому столбцу, получится
лексикографический порядок. Сортируй по исходной дате, а форматируй только для вывода.
:::

## Строки

```sql
select lower(name_city), upper(name_city)          -- регистр
     , length(name_city)                           -- длина
     , trim('  Казань  ')                          -- обрезать пробелы
     , replace(name_city, 'ё', 'е')
     , substring(name_city from 1 for 3)           -- первые 3 символа
     , position('аз' in name_city)                 -- позиция подстроки
     , concat(name_city, ' / ', name_tariff)       -- склейка (null → '')
     , name_city || ' / ' || name_tariff           -- склейка (null → null!)
  from skytaxi.city_dict;
```

::: warn
`||` с NULL даёт NULL: `'a' || null` → `null`. `concat('a', null)` → `'a'`.
Если в поле бывают пропуски, `concat` безопаснее, `||` — предсказуемее.
:::

`split_part` пригодится, если в одном поле лежит «город, улица, дом»:

```sql
select split_part('Москва, Тверская, 1', ',', 1);   -- 'Москва'
```

## CASE: if-then-else

```sql
select   id_order
       , amt_payment
       , case
             when amt_payment < 200  then 'дешёвый'
             when amt_payment < 1000 then 'средний'
             else                         'дорогой'
         end as сегмент
  from   skytaxi.order_list;
```

Условия проверяются **сверху вниз**, срабатывает первое истинное. `else` необязателен,
но без него получишь `NULL`.

`CASE` — это выражение, его можно использовать в `GROUP BY`, `ORDER BY`, внутри агрегатов:

```sql
select sum(case when is_trial then 1 else 0 end) as триалов,
       sum(case when is_trial then amt_payment else 0 end) as выручка_триалов
  from skycinema.client_sign_up;
```

::: note
`CASE` не «переиспользует» значение из предыдущей ветки. Каждое условие — самостоятельное.
:::

## COALESCE и NULLIF

```sql
coalesce(a, b, c)     -- первое не-NULL
nullif(a, b)          -- NULL, если a = b
```

Три типовых применения:

```sql
-- 1. заменить NULL нулём в сумме
coalesce(sum(amt), 0)

-- 2. защита от деления на ноль
sum(amt) / nullif(count(*), 0)

-- 3. «пустая строка → NULL»
nullif(trim(name), '')
```

## Округление

```sql
select round(123.456, 2)     -- 123.46
     , round(123.456)        -- 123
     , ceil(123.1)           -- 124
     , floor(123.9)          -- 123
```

::: trap
`round(100.0 * 3 / 7, 1)` и `round(100 * 3 / 7, 1)` дают **разное**: во втором случае
сначала происходит целочисленное деление `300 / 7 = 42`, и только потом умножение.
Всегда следи, чтобы в числителе было дробное число.
:::

## Приведение типов вручную

```sql
'42'::int
'2021-07-01'::date
123.456::numeric(10,2)
'true'::boolean
```

Иногда нужно наоборот — сравнить число со строкой в `IN`:

```sql
where id_tariff::text in ('1', '3')
```

Работает, но убивает индекс. В учебных задачах допустимо, в проде — нет.

## Проверь себя

::: task
**1.** Как посчитать количество заказов по месяцам, чтобы в результате была дата, а не текст?

<details><summary>Ответ</summary>
`select date_trunc('month', order_time) as month, count(*) from ... group by month order by month;`
`date_trunc` возвращает `timestamp` — сортировка и фильтры работают корректно.
</details>
:::

::: task
**2.** Почему `select 1/2` возвращает 0?

<details><summary>Ответ</summary>
Оба операнда целые, PostgreSQL выполняет целочисленное деление. Нужно `1::numeric/2`
или `1.0/2`.
</details>
:::

::: task
**3.** Как заменить NULL в поле на 0, не меняя остальные значения?

<details><summary>Ответ</summary>
`coalesce(поле, 0)`.
</details>
:::
