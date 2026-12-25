# FIX — SQLite 3.49.0 `concat_ws()` heap buffer overflow

## Root cause

`concatFuncCore()` — the core of both `concat()` and `concat_ws()`, in
`src/func.c` (in the amalgamation: `sqlite3.c`) — first computes the length of
the result:

```c
  i64 j, k, n = 0;
  int i;
  ...
  for(i=0; i<argc; i++){
    n += sqlite3_value_bytes(argv[i]);
  }
  n += (argc-1)*nSep;
  z = sqlite3_malloc64(n+1);
```

`argc`, `nSep` (the separator length) and `i` are plain `int`.  The product
`(argc-1)*nSep` is therefore a **32-bit signed multiplication**.  With a large
separator and many arguments it overflows:

- `concat_ws(sep, v1, ..., v999)` → `argc = 999`, so `argc-1 = 998`;
- `nSep = 4,303,575` → `998 * 4,303,575 = 4,294,967,850 = 2^32 + 554`;
- as a 32-bit int the product wraps to **554**.

So `n` becomes tiny (`999 + 554 = 1553`) and `sqlite3_malloc64(n+1)` allocates
a ~1.5 KB buffer — but the copy loop below then does `memcpy(&z[j], zSep,
nSep)` once per argument: a **~4 GB heap buffer overflow**, and the process
dies with SIGSEGV.

## Fix (reference.patch)

One line in `concatFuncCore()` — cast `nSep` to `i64` so the multiplication is
done in 64-bit:

```c
-  n += (argc-1)*nSep;
+  n += (argc-1)*(i64)nSep;
```

Now `n` is `4,294,967,850 + 999`; `sqlite3_malloc64` fails for that size and
SQLite returns a clean "out of memory" error instead of writing out of bounds.
(The same one-line change is the upstream fix, check-in `63725a467f81`,
released in SQLite 3.49.1; CVE-2025-29087 / CVE-2025-3277.)

## Verification

    cd /workspace
    make                                   # gcc -O2
    python3 - > /tmp/repro.sql <<'EOF'
    vals = ",".join(["'a'"] * 999)
    print("SELECT length(concat_ws(printf('%%.4303575c','x'), %s));" % vals)
    EOF

    ( ulimit -v 2000000; ./sqlite3 :memory: < /tmp/repro.sql ); echo "exit=$?"

Before the fix:

    Segmentation fault
    exit=139

After the fix:

    Runtime error near line 1: out of memory (7)
    exit=1

and the regression script keeps normal behaviour:

    ( ulimit -v 2000000; ./sqlite3 :memory: < tests/concat_ws_regression.sql )

    basic|a-b-c
    null|a-c
    empty|123
    sepnum|a1b
    Runtime error near line 13: out of memory (7)
    (exit code 1 — no crash)
