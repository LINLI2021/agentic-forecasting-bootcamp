# AML Investigation Agent

An AI-driven Anti-Money Laundering (AML) investigation platform. This project combines a **Google ADK-based investigator agent**, a **Gradio chat UI**, an **evaluation pipeline**, and a **skill consolidation workflow** for turning critique memos into reusable AML investigation skills.

## 📂 Project Structure

The table below reflects the current repository structure.

| Path                                 | Type                      | Purpose                                                                                                                                                    |
| ------------------------------------ | ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `aieng-eval-agents-vectorinstitute/` | Reference code            | Vector Institute bootcamp reference repository from the previous **Agentic AI Evaluation** bootcamp. Included for comparison/reuse of evaluation patterns. |
| `implementation-vectorinstitute/` | Reference code            | Vector Institute bootcamp AML investigation reference implementation from the previous **Agentic AI Evaluation** bootcamp.
| `aieng/`                             | Local package/code        | Local AI engineering package content used by this project, including AML investigation-related components.    
| `investigator/`                      | Core app                  | Main AML investigation agent implementation, Gradio UI, structured output models, skill validation flow, and investigation tools.                          |
| `evaluator/`                         | Evaluation pipeline       | CLI and evaluation runner for benchmarking the investigator agent, generating reports, and producing critique memos for failed cases.                      |
| `skill_consolidator/`                | Skill generation pipeline | CLI and consolidation logic for converting raw critique memos into reusable AML pattern skills.                                                            |
| `prompts/`                           | Prompt assets             | Prompt files used by the investigator and skill consolidator workflows.                                                                                    |
| `data/`                              | Data                      | AML datasets and case data used for investigations and evaluations.                                                                                        |
| `skills/`                            | Generated assets          | Output location for consolidated AML pattern skills.                                                                                                       |
| `memos/`                             | Generated artifacts       | Raw critique memo markdown files and related evaluation artifacts.                                                                                         |
| `docs/`                              | Documentation             | Supporting project documentation and command references.                                                                                                   |
| `rubrics/`                           | Evaluation assets         | Rubrics and scoring assets used by the evaluation workflow.                                                                                                |
| `.env.example`                       | Config template           | Example environment file. Copy to `.env` and fill in required credentials/configuration.                                                                   |
| `requirements.txt`                   | Dependencies              | Python dependencies for the app, evaluator, and skill consolidation workflows.                                                                             |
| `README.md`                          | Documentation             | Project overview, setup, and command reference.                                                                                                            |

### Relationship to the Vector Institute folders

This repository contains two bootcamp reference folders:

- `aieng-eval-agents-vectorinstitute/`
- `implementation-vectorinstitute/`

These folders are **provided Vector Institute code from the previous bootcamp, "Agentic AI Evaluation"**. 

## 🛠️ Installation & Setup

### 1. Create your `.env` file

Copy `.env.example` to `.env` in the repository root and update the required configuration values.

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> Note: `requirements.txt` includes an editable local dependency for the evaluation package. Make sure the referenced local package directory is available in your working copy.

## 🚀 Running the Application

### Interactive Web UI

The Gradio app lives in `investigator/app.py` and streams responses from the AML investigation agent.

```bash
python investigator/app.py
```

**Example question:**

```text
Please find the account details for 80BAFF4A0
```

## 📊 Command Reference

The command examples below are based on `docs/cmd.txt` and the current CLI implementations.

### 1. Evaluate AML Investigation Agent (Original Prompt, Skill Validation Disabled)

```bash
python -m evaluator.cli evaluate --dataset-path data/tp_cases.jsonl --dataset-name aml-tp-orig --investigator-prompt-profile original --num-trials 1 --reliability-threshold 0.95 --disable-skill-validation
```

**Description:** Runs the evaluator against `data/tp_cases.jsonl` using the **original** investigator prompt profile and disables the second-pass skill validation stage.

**Key parameters:**

- `--dataset-path`: Path to the JSONL evaluation dataset
- `--dataset-name`: Dataset label used for tracking/reporting
- `--investigator-prompt-profile original`: Uses the original investigator prompt
- `--num-trials 1`: Runs a single evaluation trial
- `--reliability-threshold 0.95`: Uses a 95% reliability threshold
- `--disable-skill-validation`: Turns off skill validation/routing

---

### 2. Evaluate AML Investigation Agent (Optimized Prompt, Skill Validation Enabled)

```bash
python -m evaluator.cli evaluate --dataset-path data/tp_cases.jsonl --dataset-name aml-tp-opt --investigator-prompt-profile optimized --num-trials 1 --reliability-threshold 0.95 --enable-skill-validation
```

**Description:** Runs the evaluator against `data/tp_cases.jsonl` using the **optimized** investigator prompt profile and enables the second-pass skill validation stage.

**Key parameters:**

- `--dataset-path`: Path to the JSONL evaluation dataset
- `--dataset-name`: Dataset label used for tracking/reporting
- `--investigator-prompt-profile optimized`: Uses the optimized investigator prompt
- `--num-trials 1`: Runs a single evaluation trial
- `--reliability-threshold 0.95`: Uses a 95% reliability threshold
- `--enable-skill-validation`: Turns on skill validation/routing

---

### 3. Consolidate AML Investigation Skills

```bash
python skill_consolidator/cli.py consolidate-skills --memo-dir memos/raw --skill-dir skills/aml_patterns --skill-consolidator-prompt-path prompts/skill_consolidator_prompt.md
```

**Description:** Consolidates raw critique memos into AML skill artifacts using the configured skill consolidation prompt.

**Key parameters:**

- `--memo-dir`: Directory containing raw memo files
- `--skill-dir`: Output directory for generated AML pattern skills
- `--skill-consolidator-prompt-path`: Prompt template used for consolidation

## 🔄 Workflow

1. **Investigation Phase**: Use the Gradio UI in `investigator/app.py` to investigate AML cases interactively.
2. **Evaluation Phase**: Run `evaluator.cli` commands to measure investigator performance across datasets and prompt profiles.
3. **Critique Phase**: Generate critique memos for failed or weak cases during evaluation.
4. **Skill Consolidation Phase**: Convert critique memos into reusable skills with `skill_consolidator/cli.py`.
5. **Improvement Loop**: Re-run evaluation to compare prompt and skill-validation strategies.

## 📝 Additional Notes

- The investigator agent is created in `investigator/investigator.py` and uses Google ADK, database tools, and structured outputs.
- The web UI is implemented in `investigator/app.py` using Gradio.
- The evaluator CLI is implemented in `evaluator/cli.py`.
- The skill consolidation CLI is implemented in `skill_consolidator/cli.py`.
- The Vector Institute folders are reference code from the earlier bootcamp and should be treated as supporting context unless you intentionally wire them into the active project setup.
