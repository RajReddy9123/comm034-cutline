SELECT count(*) AS drafts, coalesce(sum(words),0) AS words,
       coalesce(sum(sentences),0) AS sentences,
       coalesce(round(sum(words)/sum(sentences),2),0) AS mean,
       count(*) FILTER (WHERE lines <= 3) AS fit,
       coalesce(sum(greatest(lines-3,0)),0) AS excess
FROM captions;

SELECT lines, count(*) AS drafts, min(words) AS fewest, max(words) AS most
FROM captions GROUP BY lines ORDER BY lines LIMIT 15;

WITH totals AS (
    SELECT kind, token, sum(uses) AS hits, count(*) AS drafts
    FROM terms GROUP BY kind,token
)
SELECT * FROM totals
QUALIFY row_number() OVER (
    PARTITION BY kind ORDER BY hits DESC, drafts DESC, token
) <= 10
ORDER BY kind, hits DESC, drafts DESC, token;

SELECT seq, strftime(issued AT TIME ZONE 'UTC','%Y-%m-%d %H:%M:%S') AS stamp,
       mode, added, total FROM runs ORDER BY seq DESC LIMIT 10;
