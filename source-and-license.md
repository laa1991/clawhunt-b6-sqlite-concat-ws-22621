# 来源与授权（Source and License）

## 素材来源

| 素材 | 来源 | 许可 |
|---|---|---|
| 基线源码（`task/environment/repo/`） | SQLite 3.49.0 amalgamation，<https://www.sqlite.org/2025/sqlite-amalgamation-3490000.zip> | Public domain |
| 参考解补丁（`task/solution/reference.patch`） | SQLite 3.49.1 的上游修复（check-in `63725a467f81`，2025-02-16；见 3.49.1 发布说明 2025-02-18） | Public domain |
| 隐藏用例 `tests/cases.sql` / `tests/crash_repro.sql` | 本单作者原创（按 CVE 公开描述构造的最小复现） | 同本交付 |
| 其余文字（instruction / rubric / FIX.md / trial 记录） | 本单作者原创 | 同本交付 |

SQLite 的版权声明（全文见 `task/environment/repo/LICENSE.md`）：

> SQLite is in the Public Domain. All of the code and documentation in SQLite
> has been dedicated to the public domain by the authors.
> <https://www.sqlite.org/copyright.html>

## 来源可追溯（sha256）

交付的 3.49.0 源码文件（`task/environment/repo/`）：

```
032f545fd56206903bf25309714acb924504ab599f80b51002b89d08579b0485  sqlite3.c
003d87c193f4a0e363543905deabd377924f03437e068823ec6b674a0fe31eba  sqlite3.h
b184dd1586d935133d37ad76fa353faf0a1021ff2fdedeedcc3498fff74bbb94  sqlite3ext.h
5220eebd7b176e8acae8a6b5f1b22333df401079741588e08cd1e05d524a286f  shell.c
```

`sqlite3.c` 自带的版本串：

```
SQLITE_VERSION        3.49.0
SQLITE_VERSION_NUMBER 3049000
SQLITE_SOURCE_ID      2025-02-06 11:55:18 4a7dd425dc2a0e5082a9049c9b4a9d4f199a71583d014c24b4cfe276c5a77cde
```

## 缺陷与上游修复

- 缺陷：`concatFuncCore()` 里 `n += (argc-1)*nSep;` 的乘法是 32 位 `int` 乘法；
  分隔符很大 + 参数很多时溢出，`sqlite3_malloc64` 分到小缓冲区 → `memcpy` 越界写。
- 公开编号：**CVE-2025-29087**（重复编号 CVE-2025-3277），"An integer overflow
  can be triggered in SQLite's concat_ws() function ... wild Heap Buffer overflow
  ... arbitrary code execution"。
- 上游修复：3.49.1（2025-02-18，发布说明第 2 条）check-in **`63725a467f81`**，
  `src/func.c` 一行：`n += (argc-1)*nSep;` → `n += (argc-1)*(i64)nSep;`。
  本交付的 `reference.patch` 就是这一行在 amalgamation `sqlite3.c` 上的同一处 hunk。

## 合规声明

- 无真实生产数据、无凭证、无个人隐私。
- 无第三方（付费/受限）素材；全部为 SQLite 公有领域代码与本文档作者原创文字。
- 授权覆盖 AI 模型训练与评测，并允许改写加工。
- 环境为 Ubuntu 22.04 + gcc + make + python3（Docker 镜像构建时安装，来自 Ubuntu
  官方源）；运行期无网络（`task.toml` 的 `network_mode = "no-network"`）。
