# 08. Рамка окна и скользящее среднее

`PARTITION BY` отвечает на вопрос «где считаем», `ORDER BY` — «в каком порядке».
**Рамка** (`ROWS BETWEEN ...`) — «какие именно строки вокруг текущей берём в расчёт».
Без рамки окно — вся группа; с рамкой — её кусок.

## Синтаксис рамки

```sql
функция() over (
    order by столбец
    rows between <начало> and <конец>
)
```

Границы:

| Граница | Значит |
|---|---|
| `unbounded preceding` | от первой строки группы |
| `n preceding` | n строк назад |
| `current row` | текущая строка |
| `n following` | n строк вперёд |
| `unbounded following` | до последней строки |

Например, «две предыдущие и текущая»:

```sql
avg(x) over (order by dt rows between 2 preceding and current row)
```

## Накопительная сумма

Без рамки, но с `order by`, окно по умолчанию — «от начала до текущей строки». Поэтому

```sql
select   date_trunc('month', date_loan::date) as month_credit
       , sum(amt_loan)                        as amt_loan
       , sum(sum(amt_loan)) over (order by date_trunc('month', date_loan::date))
                                              as cumulative
  from   skybank.late_collection_clients
 group by month_credit
 order by month_credit;
```

даёт кумулятивную (нарастающую) сумму: в каждой строке — сумма всех месяцев до текущего
включительно.

::: trap
Это же поведение — причина «странных» оконных сумм: написал `sum(x) over (order by dt)`
и ждёшь сумму по всей группе, а получил накопительную. Если нужна сумма по всей группе
без накопления — либо убери `order by` из окна, либо задай рамку явно:
`over (partition by g order by dt rows between unbounded preceding and unbounded following)`.
:::

## Скользящее среднее: задача

Есть ряд «сумма выданных кредитов по месяцам». Он прыгает — хочется сгладить.

```sql
with monthly as (
    select date_trunc('month', date_loan::date) as month_credit,
           sum(amt_loan)                        as amt_loan
      from skybank.late_collection_clients
     group by month_credit
)
select   month_credit
       , amt_loan
       , avg(amt_loan) over (order by month_credit
                             rows between 2 preceding and current row) as ma_3
       , avg(amt_loan) over (order by month_credit
                             rows between 6 preceding and current row) as ma_7
       , avg(amt_loan) over ()                                        as avg_all
  from   monthly
 order by month_credit;
```

Что здесь что:

- `ma_3` — среднее за 3 месяца (2 предыдущих + текущий);
- `ma_7` — среднее за 7 месяцев;
- `avg_all` — среднее по всему ряду (пустое окно `over ()`), горизонтальная линия
  для сравнения.

Результат на данных курса (первые месяцы):

| month_credit | amt_loan | ma_3 | ma_7 | avg_all |
|---|---|---|---|---|
| 2018-04-01 | 21 710 000 | 21 710 000 | 21 710 000 | 34 177 894,74 |
| 2018-05-01 | 25 500 000 | 23 605 000 | 23 605 000 | 34 177 894,74 |
| 2018-06-01 | 33 400 000 | 26 870 000 | 26 870 000 | 34 177 894,74 |
| 2018-07-01 | 28 140 000 | 29 013 333,33 | 27 187 500 | 34 177 894,74 |

Проверь руками первую строку `ma_3` для июля:
`(25 500 000 + 33 400 000 + 28 140 000) / 3 = 29 013 333,33`. Сходится.

## Двустороннее скользящее среднее

Если ряд исторический и «будущее» известно, окно можно центрировать:

```sql
avg(amt_loan) over (order by month_credit
                    rows between 3 preceding and 3 following) as ma_7_2side
```

Окно — 3 назад + текущая + 3 вперёд = 7 точек. Оно лучше показывает «локальный уровень»,
потому что не отстаёт от ряда на полокна. Но для прогноза непригодно: в последних строках
будущих значений нет.

## Ловушка: первые N значений «неправильные»

::: trap
В `ma_3` первая строка — это среднее по одной точке, вторая — по двум. Формально функция
их посчитает, но **содержательно они не сравнимы** с остальными: окно ещё не набралось.
Первое корректное значение `ma_3` — третья строка, `ma_7` — седьмая.
:::

Что с этим делать (выбери осознанно и напиши в выводах):

- оставить как есть, но не интерпретировать первые N−1 точек;
- обнулить их: `case when row_number() over (order by month_credit) >= 3 then ma_3 end`;
- начать график с N-й точки.

Преподаватель на слайдах отдельно предупреждает: «первые n значений для ma_n теряются».
Это же — типовой пункт, за который снимают баллы, если сделать вид, что всё корректно.

## ROWS vs RANGE

`rows` считает **физические строки**, `range` — **значения** сортировочного столбца.

```sql
-- 7 физических строк
rows between 6 preceding and current row

-- все строки, у которых дата в пределах 6 дней назад
range between interval '6 days' preceding and current row
```

Для месячного ряда без пропусков разницы нет. Для дневного ряда с пропусками (выходные,
праздники) `rows` даст «7 наблюдений», а `range` — «7 дней». Выбор зависит от смысла метрики.

## Считаем долю и накопленную долю

```sql
select   month_credit
       , amt_loan
       , round(100.0 * amt_loan / sum(amt_loan) over (), 1)                      as доля_проц
       , round(100.0 * sum(amt_loan) over (order by month_credit)
               / sum(amt_loan) over (), 1)                                       as накопл_проц
  from   monthly
 order by month_credit;
```

Второй столбец — ABC-анализ/Парето в чистом виде: «сколько процентов выручки набрали
к этому месяцу».

## Проверь себя

::: task
**1.** Чем `rows between 2 preceding and current row` отличается от `over (order by dt)`?

<details><summary>Ответ</summary>
Ничем по смыслу: без явной рамки `order by` даёт рамку «от начала группы до текущей
строки». Явная рамка из 3 строк — это уже скользящее окно, а не накопление.
</details>
:::

::: task
**2.** Почему в `ma_7` первые шесть значений нельзя сравнивать с остальными?

<details><summary>Ответ</summary>
Окно ещё не набрало 7 точек — среднее считается по 1, 2, … 6 значениям, поэтому оно
скачет и не отражает сглаженный уровень.
</details>
:::

::: task
**3.** Как посчитать сумму по всей группе, не накапливая?

<details><summary>Ответ</summary>
`sum(x) over (partition by g)` — без `order by`. Если `order by` нужен для других функций,
задай рамку `rows between unbounded preceding and unbounded following`.
</details>
:::
