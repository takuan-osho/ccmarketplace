---
name: agy-text
description: Restructure a given text into readable Japanese — logical structure first (main point first, one topic per paragraph, explicit connectives, lists for long enumerations), then wording — by sending it to Gemini through agy (Google Antigravity CLI). It rewrites existing text and does not write new text from scratch. Use when the user names agy, Gemini, or "another model" for restructuring or making a text easier to read, e.g. 「agy で読みやすくして」「Gemini に構成を直させて」「論理構成から整えて、agy で」「別のモデルで文章を組み立て直して」「この報告を Gemini で読みやすく再構成して」. Also offer it (do not run it unasked) when the user wants a second model's take on how a Japanese draft is organized. For a plain 「読みやすくして」 with no agy/Gemini mention, Claude rewrites the text itself and this skill is not used.
allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)
---

# agy-text

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/agy_text.py <file|-> [--context "reader, medium, purpose"] [--out result.md]
```

Run `--help` for the other options. If `${CLAUDE_SKILL_DIR}` is not expanded, use the "Base directory for this skill" path.
One call took 27–64 seconds in tests, so give the Bash call a timeout of 600000 ms.

## Judgment the script cannot make

1. If the text exists only in the conversation, write it to a file first.
2. Fill `--context` from what you know (reader, medium, purpose). Guess rather than ask.
3. Do not pass `--model` or `--effort` unless the user names a model or effort for this run. Without them, agy uses its own configured model and effort, so a newer model in agy is picked up without editing this skill.
4. Read the `[agy-text] check:` line on stderr (exit code 5 means problems). Report each problem to the user. For `new_causal`, read the sentence and say whether the new connective changes the meaning.
5. Tell the user that Gemini wrote the text. If you edit it, say which parts you changed. Write the result into the user's files only when they ask.
6. If `agy` is not available (sandbox, no network), say so. Do not write the text yourself and present it as Gemini's.

## Acknowledgments

This skill is heavily inspired by [wildriver/agy-skills](https://github.com/wildriver/agy-skills). See the plugin's `README.md` and `THIRD_PARTY_NOTICES.md`.
