SELECT count(*) AS drafts, coalesce(sum(words),0) AS words,
       coalesce(sum(sentences),0) AS sentences,
       coalesce(round(1.0*sum(words)/sum(sentences),2),0) AS mean,
       count(*) FILTER (WHERE lines <= 3) AS fit,
       coalesce(sum(CASE WHEN lines>3 THEN lines-3 ELSE 0 END),0) AS excess
FROM captions;

SELECT lines, count(*) AS drafts, min(words) AS fewest, max(words) AS most
FROM captions GROUP BY lines ORDER BY lines LIMIT 15;

WITH totals AS (
    SELECT kind, token, sum(uses) AS hits, count(*) AS drafts
    FROM terms GROUP BY kind,token
)
SELECT kind, token, hits, drafts FROM (
    SELECT *, row_number() OVER (
        PARTITION BY kind ORDER BY hits DESC, drafts DESC, token
    ) AS position FROM totals
) AS ranked WHERE position <= 10
ORDER BY kind, hits DESC, drafts DESC, token;

SELECT seq, replace(substr(issued,1,19),'T',' ') AS stamp,
       mode, added, total FROM runs ORDER BY seq DESC LIMIT 10;
