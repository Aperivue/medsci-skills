# MedSci Skills Classroom Installer

This ZIP is for non-programmer classroom installation.

## Windows

1. Unzip this folder.
2. Double-click `installers/install-windows.cmd`.
3. Restart Claude Code Desktop, Codex Desktop, or Cursor.
4. Paste this first test prompt (or, in Korean, `MedSci Skills가 설치됐는지 확인하고, 오늘 실습에 쓸 대표 스킬 5개만 보여줘.`):

```text
Check that MedSci Skills is installed and show me five skills to start with.
```

If Windows shows a security warning, choose **More info** and then **Run anyway**.
The installer copies the `skills/` folder into local agent skill folders and writes
an install log to the `.medsci-skills/logs` folder in your home folder; its last line
shows the exact path.

## macOS

1. Unzip this folder.
2. Double-click `installers/install-macos.command`.
3. Restart Claude Code Desktop, Codex Desktop, or Cursor.
4. Paste the same first test prompt above.

If macOS blocks the file, right-click it, choose **Open**, and confirm once.

## Licence

MedSci Skills is MIT — see `LICENSE`.

Some material bundled here is **not** ours and is not MIT. A few reporting-checklist
summaries carry **CC BY-NC** terms, which permit use and redistribution **with attribution
for non-commercial purposes only**; commercial use needs permission from the rights holders.
The full index is in `THIRD-PARTY-NOTICES.md`, next to this file. Read it before using these
skills in paid or commercial work.

The citation style files under `skills/manage-refs/citation_styles` are **CC BY-SA 3.0**
(share-alike: adapted copies stay under that licence); see `THIRD-PARTY-NOTICES.md`.
