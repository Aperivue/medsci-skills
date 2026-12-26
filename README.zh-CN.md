<div align="center">

# MedSci Skills：用于医学论文的 AI 技能

[English](https://github.com/Aperivue/medsci-skills/blob/main/README.md) | 简体中文 | [한국어](https://github.com/Aperivue/medsci-skills/blob/main/README.ko.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/LICENSE)
[![Release](https://img.shields.io/github/v/release/Aperivue/medsci-skills?style=flat-square&color=blue)](https://github.com/Aperivue/medsci-skills/releases/latest)
![Skills](https://img.shields.io/badge/Skills-54-brightgreen?style=flat-square)
[![npm](https://img.shields.io/npm/v/medsci-skills?style=flat-square&label=npm&color=cb3837)](https://www.npmjs.com/package/medsci-skills)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.20155321-blue?style=flat-square)](https://doi.org/10.5281/zenodo.20155321)

**Created & maintained by [Yoojin Nam, MD](https://orcid.org/0000-0001-8565-1360)**
<br>
<sub>Department of Radiology and Research Institute of Radiology, University of Ulsan College of Medicine, Asan Medical Center, Seoul, Republic of Korea</sub>

</div>

> 本页是英文 [README](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/README.md) 的简短中文摘要。两者不一致时，以英文 README 为准。

## 这是什么，适合谁

MedSci Skills 是一套面向医学论文的免费开源 [Agent Skills](https://agentskills.io)。它核查稿件中的参考文献是否真实存在，按 STROBE、CONSORT、PRISMA、TRIPOD+AI 等报告规范逐项核对稿件，并复核文中可重新计算的数字；也可协助文献检索、研究设计、统计分析、图表、论文撰写和期刊投稿，以及医学影像 AI 模型的构建和验证。
`/check-reporting` 涵盖 49 项报告规范和偏倚风险工具，`/verify-refs` 在 PubMed、CrossRef 和 OpenAlex 中查找参考文献，93 个确定性检测器会重新计算或交叉核对特定内容（参考文献元数据、算术、清单条目、数据泄漏）。
它面向在 Claude Code、Codex、Cursor 或 GitHub Copilot 中工作的医生，以及生物医学和医学工程研究人员。
技能负责起草和核查，随附的脚本会重新计算能够重新计算的内容；所有输出仍须由合格的研究人员审阅。它不是诊断工具，也不是自主撰写论文的作者。

## 能在医学论文稿件中发现哪些错误

**真实草稿。** 在用公开调查数据制作 [NHANES 示例](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/demo/03_nhanes_obesity)时，本工具自己写的初稿在一项横断面研究中用了 "predicts incident"，而横断面研究无法说明谁将来会患病。`/self-review` 指出了这一点（`CROSS_SECTIONAL_PROGNOSTIC`，Major），初稿随后改为只描述关联。同一次核查还给出了关于混杂因素的误报，已被排除。这些都记录在[审查日志](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/demo/03_nhanes_obesity/qc/self_review.md)（英文）中。

**预设错误的示例。** 下面以一段虚构的稿件文字和参考文献为例，展示两项核查如何发现预先放入的错误。结果摘自 v6.8.0 脚本的实际输出。

| 稿件中的内容 | 核查结果 |
|---|---|
| "Of 4,252 eligible participants, 583 were excluded for missing covariates, leaving 3,667" | `CASCADE_SUM` Major：4,252 - 583 = 3,669，但正文写的是 3,667 |
| "148 events occurred during 21,480 person-years (incidence rate 8.6 per 1,000 person-years)" | `RATE_BACKCALC` Major：重新计算为每 1,000 人年 6.89 |
| 一篇真实的 1988 年 ROC 曲线比较论文，作者写错 | `MISMATCH`：引文的第一作者写成 Hanley，原论文为 DeLong |
| 一篇看似合理但并不存在的 *Radiology* 论文 | `FABRICATED`：该 DOI 在任何注册机构中都不存在 |

前两项由 `/self-review` 发现，后两项由 `/verify-refs` 发现。这些是脚本计算和检索的结果，不是模型的意见；这样设计的原因见[设计预印本](https://arxiv.org/abs/2606.09500)（英文）。没有发现问题，只表示这些核查没有查出问题，不表示稿件正确。

## 安装

**无需终端**（Windows 或 macOS）：下载 [classroom 安装包](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/install.md#classroom-installer-no-terminal)，解压后双击其中的安装程序。它还会开启更新提醒，并在桌面放置 **Update MedSci Skills** 图标。如果还没有安装 Claude Code、Python 或 Node，可按 Mac 和 Windows 的[安装指南](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/setup/README.md)（英文）逐步操作。

**在终端中**运行（需要 Node 18+ 和 Python 3.9+）：

```bash
npx medsci-skills install
```

该命令把所有技能复制到 `~/.claude/skills/`（Claude Code、Cursor 和 VS Code 中的 Copilot 读取）和 `~/.agents/skills/`（Codex、Cursor 和 GitHub Copilot 读取）。
重启 agent，输入 `/orchestrate` 并描述你要做的事，它会把请求转给合适的技能。
如需在新版本发布时收到提醒，可加上 `--enable-update-notify`：Claude Code 会话开始时显示一行通知，默认关闭，没有遥测。

其他安装方式（无需终端的 classroom 安装包、Claude Code 插件、GitHub CLI `gh skill`、git clone）、更新方法，以及个别技能需要的额外工具（pandoc、R、PyTorch），见 [docs/install.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/install.md)（英文）。

## 从三个工作流开始

可以直接用名称调用技能，也可以把任务描述给 `/orchestrate`。

### 按报告规范核查稿件：`/check-reporting`

按 49 项报告规范和偏倚风险工具（STROBE、STARD、CONSORT、PRISMA 2020、TRIPOD+AI 等）逐条核查稿件，给出 PRESENT / PARTIAL / MISSING / N/A 结果和修改清单。

### 分析临床数据：`/analyze-stats`

读取去标识化的数据文件（CSV、Excel 或 TSV）和研究问题，先给出分析计划供你确认，再运行 Python（或 R）代码，输出表格、图和 manifest。

### 核查参考文献是否真实：`/verify-refs`

在 PubMed、CrossRef 和 OpenAlex 中查找每条参考文献，标记为 OK、MISMATCH、UNVERIFIED 或 FABRICATED，写入 `qc/reference_audit.json`；只报告，从不修改你的参考文献。

### 其他研究任务

| 当前阶段 | 可以这样说 | 得到什么 |
|---|---|---|
| 正在设计研究 | [`/calc-sample-size`](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/skills/calc-sample-size.md) "比较两个 AUC 需要多少患者？" | 合适的检验、R 或 Python 代码，以及供 IRB 使用的说明段落 |
| 开始系统综述 | [`/meta-analysis`](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/skills/meta-analysis.md) "针对这个问题设计一项诊断准确性荟萃分析" | 方案、检索策略、筛选和提取表，随后是合并分析和 PRISMA 报告 |
| 即将投稿 | [`/self-review`](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/skills/self-review.md) "像审稿人一样审阅这份初稿" | 可能出现的 Major 和 Minor 意见及修改方法，包括数值和引用核查 |
| 选择期刊 | [`/find-journal`](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/skills/find-journal.md) "这篇摘要适合投哪里？" | 按收稿范围匹配程度排序的期刊及其 AI 使用披露政策；影响因子和发表费用请自行核实 |
| 收到审稿意见 | [`/revise`](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/skills/revise.md) "回复这些审稿意见" | 编号的意见、逐条回复初稿，以及标出修改之处的稿件 |

更长的流程（投稿前审核、从数据到稿件、系统综述）见 [docs/workflows.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/workflows.md)；基于公开数据集的五个完整示例见 [docs/demos.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/demos.md)。

## 技能列表

全部 54 个技能按研究阶段分组的表格（每个技能名都链接到其说明页）见英文 README 的 [Skills 一节](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/README.md#skills)。在终端中，`npx medsci-skills list` 会列出相同的分组。不确定该用哪个时，从 `/orchestrate` 开始。

v6 中改名的技能（旧名称在 v7 之前仍可使用）：`imaging-data` ← `preprocess-imaging`、`profile-imaging`；`model-assessment` ← `explainability`、`model-evaluation`、`model-validation`、`uncertainty-imaging`；`model-selection` ← `architecture-zoo`、`model-sourcing`。从 v5 升级请看 [MIGRATION-v6.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/MIGRATION-v6.md)（英文）。

## 患者数据与安全

不要把可识别身份的患者数据交给 agent。`/deidentify` 在本地运行，不联网，也不调用 AI：它用正则表达式和启发式规则（含十二个国家的 locale 包）检测受保护的健康信息（PHI），经你交互审核后进行假名化；`/analyze-stats` 在使用原始数据文件前会询问其中是否含有患者标识符。这些是科研效率工具，不是临床决策支持：它们未经临床验证，不能替代专家审查，任何输出在用于发表或临床场景之前都必须由合格的研究人员核对。93 个确定性检测器会重新计算或交叉核对特定内容（参考文献元数据、算术、清单条目、数据泄漏）；运行后没有发现问题，只说明这些检查没有找到问题，不代表稿件正确。[MEDSCI_AUDIT.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/MEDSCI_AUDIT.md) 列出了每个检测器以及其中哪些经过正式评估；参考文献查询使用 [docs/connectors.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/docs/connectors.md) 中列出的公开、无需密钥的 API。

## 引用

如果 MedSci Skills 帮助你完成了稿件、研究方案或分析，请引用它。可以在 Methods 或 Acknowledgements 中写（注明你实际使用的版本）：

> Reporting-guideline compliance, reference verification, and pre-submission integrity checks
> were assisted by MedSci Skills (version X.Y.Z; https://github.com/Aperivue/medsci-skills;
> archived at Zenodo, https://doi.org/10.5281/zenodo.20155321).

BibTeX（软件本身，以及介绍其设计的预印本）：

```bibtex
@software{nam_medsci_skills,
  author    = {Nam, Yoojin},
  title     = {{MedSci Skills: Claude Code Skills for the Medical Research Lifecycle}},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.20155321},
  url       = {https://github.com/Aperivue/medsci-skills}
}

@article{nam2026agentic,
  author  = {Nam, Yoojin and Jeong, Jinhoon and Kim, Namkug},
  title   = {{Deterministic Integrity Gates for LLM-Assisted Clinical Manuscript
             Preparation: An Auditable Biomedical Informatics Architecture}},
  year    = {2026},
  journal = {arXiv preprint arXiv:2606.09500},
  url     = {https://arxiv.org/abs/2606.09500}
}
```

Zenodo concept DOI [10.5281/zenodo.20155321](https://doi.org/10.5281/zenodo.20155321) 始终指向最新版本；[`CITATION.cff`](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/CITATION.cff) 提供机器可读的引用元数据。

## 许可证

MIT 许可证，见 [LICENSE](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/LICENSE)。
部分随附材料不属于本项目，也不适用 MIT：官方规范模板、CSL 引文样式和少数清单摘要有各自的条款，其中包括限制商业使用的 CC BY-NC。它们都列在 [THIRD-PARTY-NOTICES.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/THIRD-PARTY-NOTICES.md) 中。
报告规范清单保留其来源的条款；其中几项没有开放许可，因此只以我们自己的话写成摘要收录，逐项记录见 [check-reporting 的 LICENSES.md](https://github.com/Aperivue/medsci-skills/blob/v6.8.0/skills/check-reporting/references/LICENSES.md)。
可选依赖：`pdf_to_md.py` 使用 [pymupdf4llm](https://pymupdf.readthedocs.io)（AGPL-3.0），不随附，需要时由用户自行 `pip install pymupdf4llm`。

Built by [Aperivue](https://aperivue.com). Project page: [aperivue.com/skills](https://aperivue.com/skills).
