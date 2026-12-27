# Classroom Materials: Vibe-Coding Medical Research

Use this file as the source for slides, handouts, LMS notices, and email
announcements.

## Student Setup Handout

### Before Class

Install one desktop agent app:

- Claude Code Desktop with a paid Claude plan
- Codex Desktop with a ChatGPT plan that supports Codex
- Cursor if you already use it

Windows users should install Git for Windows if their desktop app asks for Git.
Do not install WSL unless you already know why you need it.

### Download

Windows:

```text
https://github.com/Aperivue/medsci-skills/releases/latest/download/medsci-skills-classroom-windows.zip
```

macOS:

```text
https://github.com/Aperivue/medsci-skills/releases/latest/download/medsci-skills-classroom-macos.zip
```

### Install

Windows:

1. Download the Windows ZIP.
2. Unzip it.
3. Double-click `installers/install-windows.cmd`.
4. Restart your desktop agent app.

macOS:

1. Download the macOS ZIP.
2. Unzip it.
3. Double-click `installers/install-macos.command`.
4. Restart your desktop agent app.

First test prompt:

```text
Check that MedSci Skills is installed and show me five skills to start with.
```

## First-Class Teaching Scope

Install the full skill set, but teach only five entry skills:

| Skill | First task |
|---|---|
| `search-lit` | Find 5-10 verified references. |
| `analyze-stats` | Make a simple baseline or result table. |
| `make-figures` | Create one publication-ready figure. |
| `write-paper` | Draft one manuscript section. |
| `check-reporting` | Check one draft against a reporting guideline. |

Avoid `orchestrate --e2e` during the first session.

## Safe First Prompts

Reference search:

```text
Use search-lit to find just 8 papers on diabetic nephropathy CT radiomics in PubMed. Put only those with a verified PMID/DOI in a table, and show me the search query too.
```

Baseline table:

```text
Use analyze-stats to make a baseline table from this CSV. The group variable is treatment; compare age, sex, BMI and diabetes. First summarise the analysis plan in 5 lines, and go ahead only after I confirm it.
```

Figure:

```text
Use make-figures to make one forest plot from this results table. For journal submission, give me a 300 dpi PNG together with a draft caption.
```

Results section:

```text
Use write-paper to write only 2 paragraphs of the Results section from the results below. Leave out any Discussion-style interpretation; report only the numbers and directions, accurately.
```

Reporting check:

```text
Use check-reporting to show how far this draft meets the STROBE items, as a PRESENT/PARTIAL/MISSING table. Mark separately only the items that can be fixed.
```

## Token-Saving Rules for Students

- Ask for one task at a time.
- Limit reference searches to 5-10 papers at first.
- Ask the model to read only the relevant file or skill.
- Do not ask it to inspect the entire repository.
- Do not start with full paper automation.
- Stop after each output and review before continuing.

## Instructor Troubleshooting

| Symptom | Likely cause | Quick fix |
|---|---|---|
| Windows blocks installer | Downloaded script warning | More info -> Run anyway. |
| Installer says Python missing | Python not installed or not on PATH | Install Python 3, then rerun. |
| Claude/Codex does not see skills | App was not restarted | Quit fully and reopen. |
| Cursor does not see skills | No project rule installed | Run installer with `--cursor-project` or add `.cursor/rules/medsci-skills.mdc`. |
| Model reads too much | Prompt too broad | Ask for one skill and one task only. |
| Full pipeline stalls | Task too large for plan | Split into table -> figure -> section -> check. |

## Announcement Email

Subject:

```text
[Vibe-Coding Medical Research] Installing MedSci Skills
```

Body:

```text
Hello,

In the next class we will use MedSci Skills to practise making tables, making figures,
writing manuscript text and searching for references. Please install the file below before class.

Windows:
https://github.com/Aperivue/medsci-skills/releases/latest/download/medsci-skills-classroom-windows.zip

macOS:
https://github.com/Aperivue/medsci-skills/releases/latest/download/medsci-skills-classroom-macos.zip

How to install:
1. Download the ZIP file for your operating system.
2. Unzip it.
3. On Windows, double-click installers/install-windows.cmd.
   On macOS, double-click installers/install-macos.command.
4. Quit Claude Code Desktop, Codex Desktop or Cursor completely, then open it again.
5. Paste the sentence below to check the installation.

Check that MedSci Skills is installed and show me five skills to start with.

If Windows shows a security warning, choose "More info" -> "Run anyway".
If you have trouble installing, come 10 minutes before class and we will look at it together.

Thank you.
```

## Short LMS Notice

```text
Please install MedSci Skills before class.

Windows:
https://github.com/Aperivue/medsci-skills/releases/latest/download/medsci-skills-classroom-windows.zip

macOS:
https://github.com/Aperivue/medsci-skills/releases/latest/download/medsci-skills-classroom-macos.zip

Unzip it, then double-click installers/install-windows.cmd on Windows
or installers/install-macos.command on macOS.
After installing, restart Claude Code, Codex or Cursor.
```

## Slide Outline

1. What MedSci Skills adds to a desktop agent
2. Why we install the full set but practice small tasks
3. Setup check
4. Task 1: verified references
5. Task 2: table
6. Task 3: figure
7. Task 4: Results paragraph
8. Task 5: reporting checklist
9. How to split large research work into safe small prompts
10. Common failure modes and how to recover
