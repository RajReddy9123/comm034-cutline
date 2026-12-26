CREATE TABLE captions (
    id VARCHAR PRIMARY KEY, source VARCHAR, received TIMESTAMPTZ,
    bytes INT, words INT, sentences INT, chars INT, lines INT,
    mean DOUBLE, median DOUBLE, sd DOUBLE
);
CREATE TABLE terms (
    id VARCHAR REFERENCES captions(id), kind VARCHAR, token VARCHAR, uses INT,
    PRIMARY KEY(id, kind, token)
);
CREATE TABLE runs (
    seq INT PRIMARY KEY, issued TIMESTAMPTZ, mode VARCHAR, added INT, total INT
);
