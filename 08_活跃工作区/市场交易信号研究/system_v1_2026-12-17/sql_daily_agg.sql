WITH r AS (
  SELECT thscode, date, close AS c, amount AS amt, volume AS vol,
         close / lag(close) OVER (PARTITION BY thscode ORDER BY date) - 1.0 AS ret
  FROM v_daily_qfq
), f AS (
  SELECT * FROM r WHERE amt > 0 AND ret IS NOT NULL
)
SELECT date,
  count(*) AS n,
  sum(CASE WHEN ret > 1e-9 THEN 1 ELSE 0 END) AS A,
  sum(CASE WHEN ret < -1e-9 THEN 1 ELSE 0 END) AS D,
  sum(CASE WHEN abs(ret) <= 1e-9 THEN 1 ELSE 0 END) AS U,
  sum(CASE WHEN ret > 1e-9 THEN amt ELSE 0 END) AS Ea,
  sum(CASE WHEN ret < -1e-9 THEN amt ELSE 0 END) AS Ed,
  sum(CASE WHEN ret > 1e-9 THEN vol ELSE 0 END) AS Va,
  sum(CASE WHEN ret < -1e-9 THEN vol ELSE 0 END) AS Vd,
  sum(amt) AS Etot,
  sum(vol) AS Vtot
FROM f
GROUP BY date
ORDER BY date
