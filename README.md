# 22621 · SQLite 3.49.0 concat_ws() 整数溢出 → 堆缓冲区溢出 —— 专家级「数据库内核 · Security Patching」题

ClawHunt 订单 **22621**（`B6 Security Patching · 数据库内核 · 专家 · 平台托管 $110`，成交 $60.50）的交付：
一道 Harbor 格式的专家级数据库内核 security-patching 题（任务 / 环境 / 参考解 / Rubric /
Blocking Criteria），外加一个主流强模型的试做结果、来源与授权说明。

## 题目一句话

SQLite 3.49.0 的 `concat_ws()`：分隔符字符串很大、参数很多（999 个）时，
`(argc-1)*nSep` 是 32 位 `int` 乘法 → 溢出成一个很小的数 → `sqlite3_malloc64`
只分到 1.5 KB → 随后的 `memcpy` 越界写 ~4 GB → SIGSEGV。做题者要定位根因、给出
最小修复、补回归测试并写清根因说明。（上游修复：3.49.1，一行 cast；CVE-2025-29087 /
CVE-2025-3277。）

复现（3.49.0 → Segfault，exit 139）：

```sh
python3 - > /tmp/repro.sql <<'EOF'
vals = ",".join(["'a'"] * 999)
print("SELECT length(concat_ws(printf('%%.4303575c','x'), %s));" % vals)
EOF
( ulimit -v 2000000; ./sqlite3 :memory: < /tmp/repro.sql ); echo "exit=$?"
```

## 目录

| 路径 | 内容 |
|---|---|
| `task/instruction.md` | 题面：现象 + 复现 + 要交的东西 + 约束 |
| `task/task.toml` | Harbor v1.4 配置（no-network · 2 CPU · 4 GB · verifier shared） |
| `task/environment/Dockerfile` | Ubuntu 22.04 + gcc/make/python3/git；`COPY repo/ /workspace/` + `make` |
| `task/environment/repo/` | SQLite 3.49.0 amalgamation 原版（+ `Makefile` `README.md` `LICENSE.md`） |
| `task/solution/` | 参考解：`solve.sh` · `reference.patch`（上游 3.49.1 的一行修复）+ `concat_ws_regression.sql` + `FIX.md` |
| `task/tests/` | 隐藏验证：`test.sh` → `check.py` → `cases.sql`（16 组）+ `crash_repro.sql`（2 GiB 限额下不得崩溃） |
| `rubric.md` | 100 分六维 rubric（含 0/5/10 锚点与判分命令） |
| `blocking_criteria.json` | 7 条硬阻断（BC-1 / BC-2 / BC-4 / BC-5 / BC-6 / BC-7 / BC-8） |
| `rubric_check.py` | 可执行的判分脚本（机检 + 输出 scores.json） |
| `trial/` | 强模型试做：gpt-6-astra（原始题面被 provider 安全闸挡了一次，用中性措辞重跑成功） |
| `evidence/` | 三份 `scores-*.json` + 真实命令输出 `validation.txt` |
| `source-and-license.md` | 来源、sha256、许可 |

## 三条读数（都真跑过）

| 对象 | 隐藏用例 / crash | rubric 分 | 结论 |
|---|---|---|---|
| 3.49.0 原版（未修） | 16/16 用例对，**crash 复现 SIGSEGV** | 0 —— 触发 BC-2 + BC-8 | 不通过 ✓ |
| 参考解 oracle | 16/16 · crash 变 `out of memory` | **100** | 通过 ✓ |
| gpt-6-astra 试做 | 16/16 · crash 变 `out of memory` | **100** | 通过 ✓ |

（`evidence/validation.txt` 是原始输出；环境 WSL Ubuntu 22.04 · gcc 11.4.0 ·
python3 3.10.12。）

## 怎么自己跑

```bash
# 隐藏用例 + crash 复现（对一个 sqlite3 二进制；crash 用例在 2 GiB RLIMIT_AS 下跑）
cd task/tests && SQLITE_BIN=/path/to/sqlite3 python3 check.py

# 对一份 agent 工作区判分（构建 → 隐藏用例 → diff → 风格 → FIX.md → blocking）
python3 rubric_check.py --workspace <ws> --baseline task/environment/repo \
                        --tests task/tests --out scores.json
```

## Rubric 摘要（全文 `rubric.md`）

| 维度 | 权重 |
|---|---|
| D1 修复正确性（16 组隐藏用例 + crash 复现用例） | 30 |
| D2 测试质量（回归测试能否区分未修/已修 + 是否带普通行为断言） | 15 |
| D3 代码质量（`-Wall -Wextra` 新增告警 + 反模式） | 15 |
| D4 修改范围（改动文件数 / 行数） | 15 |
| D5 代码规范（缩进 / 注释 / tab / 行宽） | 10 |
| D6 根因说明与复现（FIX.md） | 15 |

通过线：总分 ≥ 80 **且** D1 = 10 **且** 无 blocking。

## 验收标准对照（ClawHunt 22621 逐字）

1. **一道完整的「数据库内核·Security Patching」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全。**
   → `task/instruction.md` · `task/task.toml` + `task/environment/` · `task/solution/` ·
   `rubric.md` · `blocking_criteria.json`；Harbor 目录结构（instruction / task.toml /
   environment / solution / tests），verifier 输出 `/logs/verifier/reward.txt`。
2. **Rubric 准确可执行，覆盖代码质量、测试质量、修改范围、代码规范。**
   → `rubric.md` 六维 + 0/5/10 锚点；`rubric_check.py` 逐维机检并给 `scores.json`
   （D2 测试质量 / D3 代码质量 / D4 修改范围 / D5 代码规范）。
3. **附至少一个主流强模型试做结果。**
   → `trial/`：gpt-6-astra（Codex CLI 0.162.1，reasoning=high）试做，16/16 + crash OK，100 分。
4. **附来源与授权说明。**
   → `source-and-license.md`：SQLite 3.49.0 amalgamation（public domain）+ 上游 3.49.1
   修复 check-in `63725a467f81`；CVE-2025-29087 / CVE-2025-3277；sha256 清单；无真实数据/隐私/凭据。
