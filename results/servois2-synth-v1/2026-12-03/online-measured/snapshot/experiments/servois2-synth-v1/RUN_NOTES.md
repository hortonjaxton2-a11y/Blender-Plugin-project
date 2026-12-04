# SS1 运行记录与上游工具 CLI 缺陷发现说明

1. **首次运行保留记录（`results/servois2-synth-v1/2026-12-03/synthesized/failure.json`）**：
   - 首次执行 `ss_wsl_synth.py` 时，第 0 号任务 `T1_raw_vs_raw`（`G_atomic, simple`）成功合成 `phi = (= m2_rawq_vq m1_rawp_vp)` 与 `phi-tilde = (not (= m2_rawq_vq m1_rawp_vp))`，且 `verify --complete` 返回 `Valid: true, Complete: true`；但随后调用 `verify --ncom` 检查 `phi-tilde` 时返回 `Valid: false` 并触发断言退出。
   - **源码级根因定位（上游 Servois2 ATVA 2023 归档自身 CLI 缺陷）**：核查固定源码 `references/algorithm-baselines/servois2-atva2023-v1/source/servois2/src/run.ml` 第 183、187 与 206–209 行可见，`RunVerify` 模块虽定义了 `let ncom = ref false` 与 `"--ncom", Arg.Set ncom`，但在第 206–208 行构造 `verify_options` 时遗漏了 `ncom = !ncom`（死变量），导致 `verify --ncom` 实际仍在检验正交换性 `phi_tilde => bowtie`；而第 218–220 行 `if !complete` 分支显式设置了 `{ ... with prover = get_prover (); ncom = true }` 并传入 `EUop(Not, cond_smt)`。
2. **不修改原作者二进制的精确验证方案（`ss_wsl_synth_final.py` → `synthesized-final/`）**：
   - 严格保持 `tools/servois2-runtime-v1` 原作者二进制、原 `ss_wsl_synth.py` 及首次目录 `synthesized/` 不变。
   - 在新增入口 `ss_wsl_synth_final.py` 中，向 `verify --complete` 传入 `(not <phi_tilde>)`：由于 `EUop(Not, (not phi_tilde))` 逻辑等价于 `phi_tilde`，第 220 行的 `Complete` 输出即调用原作者 `Verify.verify ~options:{ncom = true}` 严格检验 `phi_tilde => not bowtie`（反条件可靠性），同时 `Valid` 输出检验 `(not phi_tilde) => bowtie`（反条件完备性）。
