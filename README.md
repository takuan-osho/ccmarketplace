# ccmarketplace

Personal Claude Code plugin marketplace with productivity skills for git workflows, reporting, and development tools.

## Installation

Add this marketplace to Claude Code:

 ```
/plugin marketplace add takuan-osho/ccmarketplace
```

Then browse and install plugins:

```
/plugin
```

## Available Plugins

### Git Workflow

| Plugin | Description |
|--------|-------------|
| [create-pr](plugins/create-pr/) | Create Pull Request with Conventional Commits format |
| [gcm](plugins/gcm/) | Generate Git Commit Message from staged changes |

### Documentation & Reporting

| Plugin | Description |
|--------|-------------|
| [interview](plugins/interview/) | Run iterative clarification interviews until Do / Don't do / Done are clear |
| [report](plugins/report/) | Create structured reports in GitHub Flavored Markdown |
| [tdl](plugins/tdl/) | Traceable Development Lifecycle with end-to-end traceability |

### Development Tools

| Plugin | Description |
|--------|-------------|
| [k6-docs](plugins/k6-docs/) | Access Grafana k6 documentation for load testing |
| [gemini-search](plugins/gemini-search/) | Web search using Google Gemini CLI |
| [multi-ai-collab](plugins/multi-ai-collab/) | Orchestrate multiple AI agents with specialized personas for cross-review |

### Writing

| Plugin | Description |
|--------|-------------|
| [japanese-tech-writing](plugins/japanese-tech-writing/) | Japanese technical writing norms for technical documents and articles |
| [cognitive-rhythm-writing](plugins/cognitive-rhythm-writing/) | Cognitive rhythm and pacing for Japanese expository writing (use with japanese-tech-writing) |
| [agy-text](plugins/agy-text/) | Restructure a given text into readable Japanese with Gemini through agy (Antigravity CLI) |

### Translation

| Plugin | Description |
|--------|-------------|
| [plamo-bridge](plugins/plamo-bridge/) | Claude replies in English, and a local PLaMo 3 Translate model shows each reply in your language |
