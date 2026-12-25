# concat_ws() allocation overflow

The bug is in `concatFuncCore()` in `sqlite3.c`, shared by `concat()` and
`concat_ws()`. Its allocation estimate includes:

```c
n += (argc-1)*nSep;
```

Although `n` is an `i64`, both multiplication operands are `int`. The product
is evaluated in signed 32-bit arithmetic before being added to `n`. A large
separator and many arguments cause signed integer overflow (undefined behavior).

The reproducer passes 999 values, requiring 998 separators of 4,303,575 bytes.
Their product is 4,294,967,850 bytes. In the supplied optimized build, the
overflowed product becomes 554. Including the 999 one-byte values and trailing
NUL, the allocation request is only 1,554 bytes instead of 4,294,968,850 bytes.
The subsequent `memcpy()` calls still copy full separators, overrun this buffer,
and crash the process.

The one-line fix casts `nSep` before multiplication:

```c
n += (argc-1)*(i64)nSep;
```

This computes the product in 64-bit arithmetic. The existing `sqlite3_malloc64()`
allocation limit rejects this oversized request, and the existing error path
reports `out of memory`. No public API, argument handling, or normal SQL behavior
changes.

## Verification

Commands were run from the workspace with the supplied Makefile. `make` uses
`cc -O2`, where `cc` is GCC 11.4.0 in this environment.

```sh
make
python3 - > /tmp/repro.sql <<'EOF'
vals = ",".join(["'a'"] * 999)
print("SELECT length(concat_ws(printf('%%.4303575c','x'), %s));" % vals)
EOF
(ulimit -c 0; ulimit -v 2000000; ./sqlite3 :memory: < /tmp/repro.sql)
echo "reproducer exit=$?"
(ulimit -c 0; ulimit -v 2000000; ./sqlite3 :memory: < tests/concat_ws_regression.sql)
echo "regression exit=$?"
```

Before patching, both queries crashed with a segmentation fault and exit status
139. After patching and rebuilding with `make`, both reported a clean SQL error,
`out of memory (7)`, and exited with status 1. Status 1 is expected because the
plain SQL regression script deliberately triggers an allocation error.

The patched regression script produced this stdout, including the statement
after the large call:

```text
a-b
1
1
1
1
after-large-case
```

The normal cases check separator insertion, NULL values, a NULL separator, a
single value, and the shared `concat()` implementation. The output and the
999-value count were also checked programmatically:

```sh
(ulimit -c 0; ulimit -v 2000000; ./sqlite3 :memory: < tests/concat_ws_regression.sql > /tmp/concat_ws_regression.out 2> /tmp/concat_ws_regression.err)
echo "regression exit=$?"
python3 - <<'PY'
from pathlib import Path
assert Path('/tmp/concat_ws_regression.out').read_text() == 'a-b\n1\n1\n1\n1\nafter-large-case\n'
assert 'out of memory' in Path('/tmp/concat_ws_regression.err').read_text()
sql = Path('tests/concat_ws_regression.sql').read_text()
large_case = sql.split("SELECT length(concat_ws(", 1)[1].split('));', 1)[0]
assert large_case.count("'a'") == 999
print('Regression output and argument count verified.')
PY
git diff --check
```

All assertions and the whitespace check passed.
