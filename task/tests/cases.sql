PRAGMA automatic_index = off;

.print @@cws_basic
SELECT concat_ws('-', 'a', 'b', 'c');
.print @@cws_null_skip
SELECT concat_ws('-', 'a', NULL, 'c');
.print @@cws_null_sep
SELECT concat_ws(NULL, 'a', 'b');
.print @@cws_single
SELECT concat_ws('-', 'x');
.print @@cws_empty_sep
SELECT concat_ws('', 1, 2, 3);
.print @@cws_num_sep
SELECT concat_ws(1, 'a', 'b');
.print @@cws_unicode
SELECT concat_ws('-', '中', '文');
.print @@cws_many_args
SELECT length(concat_ws('-', 'a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a'));
.print @@cws_big_sep_ok
SELECT length(concat_ws(printf('%.10000c','x'), 'a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a','a'));

.print @@reg_window
CREATE TABLE r(x INTEGER);
INSERT INTO r VALUES(3),(1),(2);
SELECT x, row_number() OVER (ORDER BY x) FROM r;
.print @@reg_cte
WITH c AS (SELECT x*2 AS y FROM r) SELECT sum(y) FROM c;
.print @@reg_join
CREATE TABLE r2(k INTEGER, v TEXT);
INSERT INTO r2 VALUES(1,'one'),(2,'two');
SELECT r.x, r2.v FROM r JOIN r2 ON r2.k = r.x ORDER BY r.x;
.print @@reg_json
SELECT json_extract('{"a":1,"b":[2,3]}','$.a'), json_array_length('{"a":1,"b":[2,3]}','$.b');
.print @@reg_groupby
SELECT x%2 AS m, count(*) FROM r GROUP BY 1 ORDER BY 1;
.print @@reg_concat
SELECT concat('a','b','c'), concat(NULL,'b');
.print @@reg_substr
SELECT substr('abcdef', 2, 3), length('abcdef');
