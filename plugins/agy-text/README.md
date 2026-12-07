# agy-text

A skill that sends a given text to Gemini through agy (Google Antigravity CLI) and gets it back restructured as readable Japanese.
It reorganizes the logical structure first (main point first, one topic per paragraph, explicit connectives, lists for long enumerations), then the wording.
It rewrites existing text. It does not write new text from scratch.

## Requirements

- Antigravity CLI (`agy`) on `PATH`, signed in. Set `AGY_BIN` if it is somewhere else.
- Python 3.
- Optional: `textlint-ai-words` on `PATH`. Without it, the AI-flavored-word check is skipped.

## Model and effort

The skill does not fix a model. Unless you name a model or effort for a run, agy uses the model and effort set in its own settings (`~/.gemini/antigravity-cli/settings.json`).
When a newer model comes out, change it once in agy.

## Installation

```
/plugin install agy-text --marketplace takuan-osho/ccmarketplace
```

This adds the marketplace and installs the plugin in one step (Claude Code 2.1.275 or later).

## Usage

The skill triggers when you name agy or Gemini, for example:

```
notes/incident.md を agy で論理構成から読みやすくして
```

After the call, the script compares the result with the source (numbers, code blocks, new causal connectives, AI-flavored words, headings) and prints one `[agy-text] check:` line.
It exits with code 5 when it finds problems.

## Tests

```bash
cd plugins/agy-text
python3 -m unittest discover -s tests
```

The tests use a fake `agy`, so they need neither network access nor an Antigravity account.

## Acknowledgments

This skill is heavily inspired by [wildriver/agy-skills](https://github.com/wildriver/agy-skills).
Many thanks to wildriver for the idea and the original implementation.
The adapted code and its license notice are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

MIT. See [LICENSE](LICENSE).
