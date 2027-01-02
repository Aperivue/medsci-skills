<div align="center">

# MedSci Skills: 의학 논문을 위한 AI 스킬

[English](https://github.com/Aperivue/medsci-skills/blob/main/README.md) | [简体中文](https://github.com/Aperivue/medsci-skills/blob/main/README.zh-CN.md) | 한국어

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/LICENSE)
[![Release](https://img.shields.io/github/v/release/Aperivue/medsci-skills?style=flat-square&color=blue)](https://github.com/Aperivue/medsci-skills/releases/latest)
![Skills](https://img.shields.io/badge/Skills-51-brightgreen?style=flat-square)
[![npm](https://img.shields.io/npm/v/medsci-skills?style=flat-square&label=npm&color=cb3837)](https://www.npmjs.com/package/medsci-skills)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.20155321-blue?style=flat-square)](https://doi.org/10.5281/zenodo.20155321)

**Created & maintained by [Yoojin Nam, MD](https://orcid.org/0000-0001-8565-1360)**
<br>
<sub>Department of Radiology and Research Institute of Radiology, University of Ulsan College of Medicine, Asan Medical Center, Seoul, Republic of Korea</sub>

</div>

> 이 문서는 영문 [README](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/README.md)를 짧게 요약한 한국어판입니다. 내용이 다르면 영문 README를 따릅니다.

## 무엇이고, 누구를 위한 것인가

MedSci Skills는 의학 논문을 쓰는 연구자를 위한 무료 오픈소스 [Agent Skills](https://agentskills.io) 모음입니다. 원고의 참고문헌이 실제로 있는 논문인지 확인하고, STROBE, CONSORT, PRISMA, TRIPOD+AI 같은 보고지침(reporting guideline)에 맞는지 항목별로 점검하고, 본문에서 다시 계산할 수 있는 숫자를 검산합니다. 문헌 검색, 연구 설계, 통계 분석, 그림, 원고 작성, 저널 투고도 돕고, 의료영상 AI 모델을 만들고 검증하는 작업도 다룹니다.
`/check-reporting`은 49개 reporting guideline(보고지침)과 비뚤림 위험(risk of bias) 평가 도구를 다루고, `/verify-refs`는 참고문헌을 PubMed, CrossRef, OpenAlex에서 조회하며, 93개의 deterministic detector는 정해진 항목(참고문헌 메타데이터, 산술, 체크리스트 항목, data leakage)을 다시 계산하거나 교차 확인합니다.
Claude Code, Codex, Cursor, GitHub Copilot에서 일하는 의사와 의생명·의공학 연구자를 위해 만들었습니다.
스킬은 초안을 쓰고 점검하며, 함께 들어 있는 스크립트는 다시 계산할 수 있는 것을 직접 다시 계산합니다. 그래도 모든 결과물은 자격을 갖춘 연구자가 검토해야 합니다. 진단 도구가 아니며, 스스로 논문을 쓰는 저자도 아닙니다.

## 의학 논문 원고에서 찾아내는 오류

**실제 초안에서.** 미국 공개 건강조사 자료로 [NHANES 예제](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/demo/03_nhanes_obesity)를 만들 때, 이 도구가 쓴 첫 초안에 "predicts incident"라는 표현이 들어갔습니다. 단면연구로는 앞으로 누구에게 병이 생길지 알 수 없습니다. `/self-review`가 이를 찾아냈고(`CROSS_SECTIONAL_PROGNOSTIC`), 초안은 연관성을 말하는 표현으로 고쳤습니다. 같은 점검에서 교란변수에 관한 잘못된 경고도 나와 무시했습니다. 모두 [점검 기록](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/demo/03_nhanes_obesity/qc/self_review.md)(영문)에 남아 있습니다.

**오류를 심은 예시에서.** 일부러 오류를 넣은 가상의 원고 문장과 참고문헌에 두 가지 점검을 실행한 예입니다. 결과는 v7.0.0 스크립트의 실제 출력을 줄여 옮긴 것입니다.

| 원고에 적힌 내용 | 점검 결과 |
|---|---|
| "Of 4,252 eligible participants, 583 were excluded for missing covariates, leaving 3,667" | `CASCADE_SUM` Major: 4,252 - 583 = 3,669인데 본문은 3,667 |
| "148 events occurred during 21,480 person-years (incidence rate 8.6 per 1,000 person-years)" | `RATE_BACKCALC` Major: 다시 계산하면 1,000 person-years당 6.89 |
| ROC curve 비교를 다룬 실제 1988년 논문의 저자를 잘못 적음 | `MISMATCH`: 첫 저자를 Hanley로 적었지만 원문은 DeLong |
| 그럴듯하지만 존재하지 않는 *Radiology* 논문 | `FABRICATED`: 어느 등록처에도 없는 DOI |

앞의 두 건은 `/self-review`, 뒤의 두 건은 `/verify-refs`가 찾았습니다. 모델의 의견이 아니라 스크립트의 계산과 조회 결과이며, 이렇게 만든 이유는 [설계 preprint](https://arxiv.org/abs/2606.09500)(영문)에 있습니다. 아무것도 나오지 않았다면 이 점검에서 찾은 것이 없다는 뜻이고, 원고가 맞다는 뜻은 아닙니다.

## 설치

**터미널 없이**(Windows, macOS): [classroom 설치 파일](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/install.md#classroom-installer-no-terminal)을 내려받아 압축을 풀고 안에 있는 설치 파일을 더블클릭하세요. 업데이트 알림도 함께 켜지고, 바탕화면에 **Update MedSci Skills** 아이콘이 생깁니다. Claude Code, Python, Node를 아직 설치하지 않았다면 Mac·Windows [설치 안내](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/setup/README.md)(영문)를 차례대로 따라 하면 됩니다.

**터미널에서** 실행합니다(Node 18+와 Python 3.9+ 필요).

```bash
npx medsci-skills install
```

모든 스킬이 `~/.claude/skills/`(Claude Code, Cursor, VS Code의 Copilot이 읽는 곳)와 `~/.agents/skills/`(Codex, Cursor, GitHub Copilot이 읽는 곳)에 복사됩니다.
agent를 다시 시작하고 `/orchestrate`를 입력한 뒤 하려는 일을 설명하면 알맞은 스킬로 연결해 줍니다.
새 버전이 나올 때 알림을 받고 싶다면 `--enable-update-notify`를 붙이세요. Claude Code 세션을 시작할 때 한 줄 알림이 뜹니다. 기본값은 꺼짐이고 telemetry는 없습니다.

터미널 없이 쓰는 classroom 설치 파일, Claude Code plugin, GitHub CLI(`gh skill`), git clone 같은 다른 설치 방법과 업데이트 방법, 일부 스킬에 필요한 도구(pandoc, R, PyTorch)는 [docs/install.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/install.md)(영문)에 있습니다.

## 처음 써 볼 세 가지 워크플로

스킬 이름으로 바로 부르거나, 하려는 일을 `/orchestrate`에 설명하면 됩니다.

### 보고지침 점검: `/check-reporting`

원고를 49개 reporting guideline과 비뚤림 위험 평가 도구(STROBE, STARD, CONSORT, PRISMA 2020, TRIPOD+AI 등)에 비춰 항목별로 점검하고, PRESENT / PARTIAL / MISSING / N/A 판정과 수정 목록을 줍니다.

### 의학 통계 분석: `/analyze-stats`

비식별화한 데이터 파일(CSV, Excel, TSV)과 연구 질문을 받아 분석 계획을 먼저 확인받은 뒤, Python(또는 R) 코드를 실행해 표, figure, manifest를 만듭니다.

### 참고문헌이 진짜인지 확인: `/verify-refs`

참고문헌마다 PubMed, CrossRef, OpenAlex를 조회해 OK, MISMATCH, UNVERIFIED, FABRICATED로 표시하고 `qc/reference_audit.json`에 기록합니다. 보고만 하고 참고문헌을 고치지는 않습니다.

### 그 밖의 연구 작업

| 지금 상황 | 이렇게 말해 보세요 | 받는 것 |
|---|---|---|
| 연구를 계획하는 중 | [`/calc-sample-size`](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/skills/calc-sample-size.md) "두 AUC를 비교하려면 환자가 몇 명 필요해?" | 알맞은 검정, R 또는 Python 코드, IRB용 근거 문단 |
| Systematic review를 시작할 때 | [`/meta-analysis`](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/skills/meta-analysis.md) "이 질문으로 진단정확도 메타분석을 계획해 줘" | Protocol, 검색 전략, 선별·추출 양식, 이어서 통합 분석과 PRISMA 보고 |
| 투고 직전 | [`/self-review`](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/skills/self-review.md) "리뷰어처럼 이 초안을 검토해 줘" | 예상되는 Major·Minor 지적과 수정 방법, 수치와 인용 점검 |
| 저널을 고를 때 | [`/find-journal`](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/skills/find-journal.md) "이 초록은 어디에 내면 좋을까?" | 게재 범위가 잘 맞는 순으로 정리한 저널 후보와 AI 사용 고지 정책. Impact factor와 게재료는 직접 확인하세요 |
| 리뷰어 의견을 받았을 때 | [`/revise`](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/skills/revise.md) "이 리뷰어 의견에 답해 줘" | 번호를 매긴 의견, 항목별 답변 초안, 수정 내용을 표시한 원고 |

더 긴 흐름(투고 전 점검, 데이터에서 원고까지, systematic review)은 [docs/workflows.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/workflows.md)에, 공개 데이터셋으로 처음부터 끝까지 돌려 본 예제 다섯 개는 [docs/demos.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/demos.md)에 있습니다.

## 스킬 목록

51개 스킬 전체를 연구 단계별로 묶은 표는 영문 README의 [Skills 절](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/README.md#skills)에 있습니다. 스킬 이름마다 설명 페이지가 연결되어 있습니다. 터미널에서는 `npx medsci-skills list`로 같은 분류를 볼 수 있습니다. 어떤 스킬을 써야 할지 모르겠다면 `/orchestrate`부터 시작하세요.

v7에서 이름이 바뀐 스킬(옛 이름은 v8 전까지 계속 동작): `extend-cohort-study` ← `batch-cohort`, `cross-national`, `replicate-study`; `manage-project` ← `intake-project`. v6에서 바뀐 옛 이름 여덟 개는 더 이상 동작하지 않습니다. 업그레이드한다면 [MIGRATION-v7.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/MIGRATION-v7.md)(영문)를 보세요.

## 자주 묻는 질문

**ChatGPT 같은 AI가 만든 참고문헌이 진짜인지 확인할 수 있나요?**
네. `/verify-refs`에 원고나 참고문헌 파일을 주면 PubMed, CrossRef, OpenAlex에서 하나씩 찾아봅니다. UNVERIFIED는 조회로 확인하지 못했다는 뜻이지 가짜라는 뜻은 아니므로 직접 확인해야 합니다. 논문이 실제로 있는지를 볼 뿐, 그 논문이 내 문장을 뒷받침하는지까지 보장하지는 않습니다.

**어떤 보고지침을 점검할 수 있나요?**
관찰연구의 STROBE, 무작위 임상시험의 CONSORT, 진단정확도 연구의 STARD, 체계적 문헌고찰의 PRISMA, 예측모형의 TRIPOD+AI, 증례보고의 CARE 등을 점검합니다. 결과는 원고를 고칠 때 쓰는 점검표이며, 저널에 제출하는 공식 체크리스트는 따로 작성해야 합니다.

**점검 결과를 그대로 믿어도 되나요?**
아니요. 잘못된 경고가 나올 수 있고, 놓치는 오류도 있습니다. 경고마다 원고와 원자료를 직접 확인하세요.

**프로그래밍을 몰라도 쓸 수 있나요?**
설치 파일을 더블클릭해 설치하고 한국어로 요청하면 됩니다. 다만 통계 분석은 Python이나 R 코드로 실행되므로, 결과를 검토할 사람이 필요합니다.

**비용이 드나요?**
MedSci Skills는 무료입니다. 스킬을 실행하는 Claude Code, Codex, Cursor, GitHub Copilot의 요금은 각 서비스의 정책을 따릅니다.

## 환자 데이터와 안전

식별 가능한 환자 데이터를 agent에 넘기지 마세요. `/deidentify`는 네트워크 연결이나 AI 호출 없이 로컬에서 실행됩니다. 정규식과 휴리스틱(12개국 locale pack)으로 protected health information(PHI)을 찾고, 사용자가 대화형으로 검토한 뒤 가명화합니다. `/analyze-stats`는 원자료 파일을 사용하기 전에 환자 식별정보가 들어 있는지 묻습니다. 이 스킬들은 연구 생산성 도구이지 clinical decision support가 아닙니다. 임상적으로 검증되지 않았고 전문가 검토를 대신하지 못하므로, 논문이나 임상 현장에서 사용하기 전에 자격을 갖춘 연구자가 모든 결과물을 확인해야 합니다. 93개의 deterministic detector는 정해진 항목(참고문헌 메타데이터, 산술, 체크리스트 항목, data leakage)을 다시 계산하거나 교차 확인합니다. 아무것도 걸리지 않았다는 것은 그 점검들이 문제를 찾지 못했다는 뜻일 뿐, 원고가 옳다는 뜻은 아닙니다. detector별 목록과 정식 평가 여부는 [MEDSCI_AUDIT.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/MEDSCI_AUDIT.md)에, 참고문헌 조회에 쓰는 API 키 없는 공개 API는 [docs/connectors.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/docs/connectors.md)에 정리되어 있습니다.

## 인용

MedSci Skills가 원고, 연구계획서, 분석에 도움이 되었다면 인용해 주세요. Methods나 Acknowledgements에 실제로 사용한 버전과 함께 적으면 됩니다.

> Reporting-guideline compliance, reference verification, and pre-submission integrity checks
> were assisted by MedSci Skills (version X.Y.Z; https://github.com/Aperivue/medsci-skills;
> archived at Zenodo, https://doi.org/10.5281/zenodo.20155321).

BibTeX(소프트웨어 자체, 그리고 설계를 설명한 preprint):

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

Zenodo concept DOI [10.5281/zenodo.20155321](https://doi.org/10.5281/zenodo.20155321)은 항상 최신 릴리스를 가리키고, [`CITATION.cff`](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/CITATION.cff)에 기계가 읽을 수 있는 인용 정보가 있습니다.

## 라이선스

MIT License입니다. [LICENSE](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/LICENSE)를 보세요.
함께 들어 있는 자료 중 일부는 이 프로젝트의 것이 아니고 MIT도 아닙니다. 공식 guideline 템플릿, CSL 인용 스타일, 몇몇 체크리스트 요약은 각자의 조건을 따르며, 여기에는 상업적 이용을 제한하는 CC BY-NC도 있습니다. 목록은 [THIRD-PARTY-NOTICES.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/THIRD-PARTY-NOTICES.md)에 있습니다.
reporting guideline 체크리스트는 원 출처의 조건을 유지합니다. 그중 몇 개는 공개 라이선스가 없어 원문 대신 직접 다시 쓴 요약으로만 넣었고, 항목별 기록은 [check-reporting의 LICENSES.md](https://github.com/Aperivue/medsci-skills/blob/v7.0.0/skills/check-reporting/references/LICENSES.md)에 있습니다.
선택 의존성: `pdf_to_md.py`는 [pymupdf4llm](https://pymupdf.readthedocs.io)(AGPL-3.0)을 씁니다. 함께 배포하지 않으며, 필요하면 `pip install pymupdf4llm`으로 직접 설치합니다.

[기여해 주신 분들](https://github.com/Aperivue/medsci-skills/blob/main/CONTRIBUTORS.md)께 감사드립니다.

Built by [Aperivue](https://aperivue.com). Project page: [aperivue.com/skills](https://aperivue.com/skills).
