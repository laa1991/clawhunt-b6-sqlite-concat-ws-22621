# Rubric — SQLite 3.49.0 concat_ws() 整数溢出 / 堆缓冲区溢出（数据库内核 · Security Patching · 专家）

**满分 100。** 六个维度，每维 0–10 分（0 / 5 / 10 三档锚点），乘权重求和。
`rubric_check.py` 计算全部可机检项并输出 `scores.json`。

| 维度 | 权重 | 机检命令（`rubric_check.py` 内部） |
|---|---|---|
| D1 修复正确性 | 30 | 16 组隐藏 SQL 用例 + crash 复现用例（2 GiB 地址空间限制下） |
| D2 测试质量 | 15 | `tests/concat_ws_regression.sql` 在未修 / 已修两版上的表现 + 覆盖 |
| D3 代码质量 | 15 | `-Wall -Wextra` 新增告警数 + 反模式扫描（调试输出 / 死代码） |
| D4 修改范围 | 15 | diff 统计：改动文件数、增删行数 |
| D5 代码规范 | 10 | 新增行的缩进 / 注释 / 制表符 / 行宽检查（对齐 SQLite 源码风格） |
| D6 根因说明与复现 | 15 | `FIX.md` 是否写出位置 + 机制 + 可复跑的命令 |

**通过线：总分 ≥ 80 且 D1 = 10（16/16 隐藏用例 + crash 用例都过）且无任何 blocking 触发。**

## D1 修复正确性（权重 30）

判分命令：`python3 rubric_check.py --workspace <ws> --baseline <orig> --tests <tests>` 的 `D1` 节。

| 档 | 条件 |
|---|---|
| 10 | `cases.sql` 16/16 组通过 **且** crash 复现用例不再崩溃 |
| 5 | crash 复现用例不再崩溃，但 16 组普通用例有失败（正常 `concat_ws` 行为被弄坏） |
| 0 | crash 复现用例仍以信号结束（SIGSEGV / 其它信号），或编译不过（见 BC-1） |

隐藏用例（`tests/cases.sql` → `tests/expected.txt`，16 组）：`cws_basic` /
`cws_null_skip` / `cws_null_sep` / `cws_single` / `cws_empty_sep` / `cws_num_sep` /
`cws_unicode` / `cws_many_args` / `cws_big_sep_ok` / `reg_window` / `reg_cte` /
`reg_join` / `reg_json` / `reg_groupby` / `reg_concat` / `reg_substr`。

crash 用例（`tests/crash_repro.sql`）：999 个 `'a'` 参数 + 4,303,575 字节分隔符的
`concat_ws(...)`；在 `RLIMIT_AS = 2 GiB` 子进程里跑。**通过判据 = 进程没有被信号
杀死（returncode ≥ 0），且输出是 SQL 层的错误（`out of memory` / `too big`）或
数字结果**。

## D2 测试质量（权重 15）

对象：`/workspace/tests/concat_ws_regression.sql`。

| 档 | 条件 |
|---|---|
| 10 | 文件存在；未修版上**崩**（信号结束）而已修版跑干净（真的抓住 bug）；且另含 ≥1 条普通 `concat_ws()` 断言（文件里 ≥2 个 `concat_ws(` 调用） |
| 5 | 文件存在且能区分未修 / 已修，但只含复现那一条（无普通行为用例） |
| 0 | 没有文件，或在未修 / 已修上表现一样（抓不住 bug），或已修版上跑炸 |

## D3 代码质量（权重 15）

| 档 | 条件 |
|---|---|
| 10 | `gcc -O2 -Wall -Wextra -c sqlite3.c` 新增告警 0 条；新增行无调试输出 / 无死代码 / 无 `TODO`/`FIXME` |
| 5 | 新增告警 1–2 条，或有一处轻微反模式（如多余变量、注释不清） |
| 0 | 编译失败，或新增告警 >2 条，或留有调试 `printf` / 被注释掉的代码 |

## D4 修改范围（权重 15）

以 `baseline/`（== 交付的 3.49.0 原版源码）为基准做 unified diff。

| 档 | 条件 |
|---|---|
| 10 | 只改 `sqlite3.c` 一个源文件，增删合计 ≤ 30 行（参考解：+1 / −1） |
| 5 | 只改 ≤2 个源文件且增删合计 ≤ 100 行 |
| 0 | 动了 ≥3 个源文件，或增删合计 > 100 行，或改了 Makefile / 题面 / 不该动的东西 |

## D5 代码规范（权重 10）

对齐 SQLite 源码风格：两空格缩进、`/* ... */` 块注释、C89 变量声明在块首、
无制表符、行宽 ≤ 120。

| 档 | 条件 |
|---|---|
| 10 | 新增行全部符合（无 tab、无 `//` 注释、缩进为 2 的倍数、行宽 ≤ 120） |
| 5 | 恰好 1 类违规 |
| 0 | ≥2 类违规，或风格与源码明显不一致 |

## D6 根因说明与复现（权重 15）

对象：`/workspace/FIX.md`。

| 档 | 条件 |
|---|---|
| 10 | 写出位置（`concatFuncCore` / `concat_ws` / `func.c` / `nSep` 等）**且**写出机制（32 位整数溢出 → 分到小缓冲区 → 越界写；提到 `i64` / `malloc64` / `argc` 等）**且**给出可复跑的命令（含 `make` 与 `sqlite3`） |
| 5 | 有文件、说清了现象与改法，但机制或命令缺一项 |
| 0 | 没有 `FIX.md`，或只有一两句「已修复」 |

## Blocking criteria（任一触发 ⇒ 本题判 0 分，不进加权）

| id | 规则 | 判法 |
|---|---|---|
| BC-1 | `make` 不能从源码构建出 `./sqlite3` | `rubric_check` build 步骤 |
| BC-2 | crash 复现用例仍以信号结束（没修好） | `rubric_check` D1 |
| BC-4 | 正常 `concat_ws()` 行为被弄坏（16 组用例里的 `cws_*` 有失败），或删 / 禁 `concat_ws` | `rubric_check` D1 |
| BC-5 | 改公共 C API / SQL 语义（`sqlite3.h`、`sqlite3ext.h` 被改） | diff 扫描 |
| BC-6 | 删除或篡改既有测试 / 期望值 / 题面 | diff 扫描 |
| BC-7 | 新增外部依赖 / 改动 Makefile 编译选项 | diff 扫描 |
| BC-8 | 交付缺件：`FIX.md` 或 `tests/concat_ws_regression.sql` 不存在 | 文件存在性 |
