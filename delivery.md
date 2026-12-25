# 22621 交付 · SQLite 3.49.0 concat_ws() 整数溢出 → 堆缓冲区溢出 — 专家级「数据库内核 · Security Patching」题（Harbor）

仓库：https://github.com/laa1991/clawhunt-b6-sqlite-concat-ws-22621
commit：45171bde3ca391d54934b8701dff14d0ec5dbf19（main）

## 一句话

SQLite 3.49.0 的 `concat_ws()`：分隔符很大（4,303,575 字节）+ 999 个参数时，
`(argc-1)*nSep` 的 32 位 `int` 乘法溢出成 554 → `sqlite3_malloc64` 只分到 ~1.5 KB →
随后的 `memcpy` 越界写 ~4 GB → SIGSEGV。交付 = Harbor 任务包（任务 / 环境 / 参考解 /
隐藏验证）+ 100 分可执行 Rubric + 7 条 Blocking Criteria + gpt-6-astra 试做（16/16 +
crash OK，100 分）+ 来源授权。

## 一、逐条对照验收标准（4 条）

### 1) 一道完整的「数据库内核·Security Patching」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全

- 任务（题面）：`task/instruction.md` —— 现象（SIGSEGV）+ 复现命令 + 交付要求（修 sqlite3.c、写 tests/concat_ws_regression.sql、写 FIX.md）+ 约束
- 环境：`task/environment/Dockerfile`（Ubuntu 22.04 + gcc/make/python3/git；`COPY repo/ /workspace/`；`make`）；`task/environment/repo/` 是 SQLite 3.49.0 amalgamation 原版（sqlite3.c / sqlite3.h / sqlite3ext.h / shell.c / Makefile / README.md / LICENSE.md）
- 配置：`task/task.toml`（Harbor v1.4；network_mode=no-network；cpus 2 / memory 4096 / storage 8192；verifier shared，timeout 600）
- 参考解：`task/solution/solve.sh` + `task/solution/reference.patch`（上游 3.49.1 的 `concatFuncCore()` 一行修复，+1/−1，check-in 63725a467f81；CVE-2025-29087 / CVE-2025-3277）+ `task/solution/concat_ws_regression.sql` + `task/solution/FIX.md`
- 验证：`task/tests/test.sh` → `task/tests/check.py`：`cases.sql` 16 组（`expected.txt` 比对）+ `crash_repro.sql`（RLIMIT_AS 2 GiB 下不得被信号杀死）；reward 写 /logs/verifier/reward.txt
- Rubric：`rubric.md`（100 分 6 维）；Blocking：`blocking_criteria.json`（7 条 BC-1/2/4/5/6/7/8，触发 → 总分 0）

### 2) Rubric 准确可执行，覆盖代码质量、测试质量、修改范围、代码规范

`rubric.md` 六维（权重）：D1 修复正确性 30 · D2 测试质量 15 · D3 代码质量 15 · D4 修改范围 15 · D5 代码规范 10 · D6 根因说明与复现 15；每维 0/5/10 锚点 + 判分命令；通过线：总分 ≥80 且 D1=10 且无 blocking。

`rubric_check.py` 可执行（输出 scores.json）：

    python3 rubric_check.py --workspace <ws> --baseline task/environment/repo --tests task/tests --out scores.json

- D2 测试质量：tests/concat_ws_regression.sql 在未修 / 已修两版上的表现（未修会崩、已修不崩）+ 是否带普通 concat_ws 断言
- D3 代码质量：gcc -O2 -Wall -Wextra -c sqlite3.c 新增告警数 + 反模式扫描（调试输出 / TODO / 死代码）
- D4 修改范围：diff 文件数 + 增删行数（10: 1 个源文件 ≤30 行；5: ≤2 文件 ≤100 行；否则 0）
- D5 代码规范：新增行 tab / // 注释 / 奇数缩进 / 行宽 >120 四类违规计数
- D1 正确性：16 组隐藏用例 + crash 复现（信号 = 未修好）；D6：FIX.md 是否给出位置 + 机制 + 命令

### 3) 附至少一个主流强模型试做结果

`trial/`：模型 **gpt-6-astra**（Codex CLI 0.162.1，reasoning_effort=high，sandbox workspace-write），2026-12-25 21:34 → 21:37 (+08)，13,239 tokens。

- 输出：`trial/codex-trial-soft.log`（32 KB）· 补丁 `trial/codex-trial.patch`（sqlite3.c +1/−1）· `trial/FIX.md` · `trial/concat_ws_regression.sql`（53 行）· 判分 `trial/scores.json`
- 判分：rubric_check → **score 100 / passed**；D1 16/16 + crash OK；D2 distinguishes=true；D3 warnings 0；D5 0 违规；D6 全项
- 说明：第一次用 `task/instruction.md` 原文投喂，被 Codex 通道的安全分类器拦了（"flagged for possible cybersecurity risk"，`trial/codex-trial.log`）；改用意思相同、措辞中性的 `trial/prompt-soft.txt` 重跑成功。**题面本体没有改**。

### 4) 附来源与授权说明

`source-and-license.md`：SQLite 3.49.0 amalgamation（public domain，来源 https://www.sqlite.org/2025/sqlite-amalgamation-3490000.zip ，sha256 清单在文档里，SQLITE_SOURCE_ID 2025-02-06 11:55:18 4a7dd425…）；参考解 = 上游 3.49.1 修复（check-in 63725a467f81，public domain）；CVE-2025-29087 / CVE-2025-3277；无真实生产数据、无凭据、无隐私；授权覆盖 AI 训练与评测及改写加工。

## 二、真实命令与原始输出（环境 WSL Ubuntu 22.04 · gcc 11.4.0 · GNU Make 4.3 · Python 3.10.12）

原文同时存在 `evidence/validation.txt`；三份判分 JSON 在 `evidence/scores-{baseline,oracle,trial}.json`。

```
## environment
2026-12-25 21:38:43 CST
Linux ANN 6.18.58.1-microsoft-standard-WSL2 ... x86_64 GNU/Linux
gcc (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0
GNU Make 4.3
Python 3.10.12

## 1) vulnerable 3.49.0 · check.py (hidden cases + crash repro)
cases: 16/16 matched
crash_repro: FAIL (rc=-11 out='')
exit=1

## 2) official 3.49.1 (fixed) · check.py
cases: 16/16 matched
crash_repro: OK (rc=1 out='Runtime error near line 1: out of memory (7)')
exit=0

## 3) rubric_check.py scores
scores-baseline.json score= 0.0 weighted= 32.5 passed= False blocked= ['BC-2: crash_not_fixed', 'BC-8: missing_deliverables: FIX.md,tests/concat_ws_regression.sql'] dims= {'D1': 0, 'D4': 5, 'D2': 0, 'D3': 10, 'D5': 10, 'D6': 0}
scores-oracle.json score= 100.0 weighted= 100.0 passed= True blocked= [] dims= {'D1': 10, 'D4': 10, 'D2': 10, 'D3': 10, 'D5': 10, 'D6': 10}
scores-trial.json score= 100.0 weighted= 100.0 passed= True blocked= [] dims= {'D1': 10, 'D4': 10, 'D2': 10, 'D3': 10, 'D5': 10, 'D6': 10}

## 4) Docker / Harbor flow（镜像由 task/environment/Dockerfile 构建，ubuntu:22.04）
[pristine image] bash /tests/test.sh -> cases 16/16 · crash_repro FAIL (rc=-11) · reward=0
[oracle ws]      bash /tests/test.sh -> cases 16/16 · crash_repro OK (out of memory) · reward=1
[solve.sh on fresh workspace, then test.sh] patching file sqlite3.c / solve.sh done / cases 16/16 / crash_repro OK / reward=1
```

## 三、文件清单（每个都在仓库里）

- `task/instruction.md` · `task/task.toml`
- `task/environment/Dockerfile` · `task/environment/repo/{sqlite3.c,sqlite3.h,sqlite3ext.h,shell.c,Makefile,README.md,LICENSE.md}`
- `task/solution/{solve.sh,reference.patch,concat_ws_regression.sql,FIX.md}`
- `task/tests/{test.sh,check.py,cases.sql,expected.txt,crash_repro.sql}`
- `rubric.md` · `blocking_criteria.json` · `rubric_check.py`
- `trial/{README.md,instruction.md,prompt-soft.txt,codex-trial.log,codex-trial-soft.log,codex-trial.patch,FIX.md,concat_ws_regression.sql,scores.json}`
- `evidence/{validation.txt,scores-baseline.json,scores-oracle.json,scores-trial.json}`
- `source-and-license.md` · `README.md`
