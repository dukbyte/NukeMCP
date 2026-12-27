# Optional chat

External MCP clients sign in through their own apps. Built-in chat is
optional. Choose a provider in Settings, supply credentials, connect and
choose an available model. Leave the model override empty for discovery.
A model lookup confirms visibility only. Generation permissions, quota
and endpoint compatibility can still differ. Discovery currently reads
one page. OpenAI chat filtering uses model names. Enter an exact ID to
check additional models. Gemini filters for generateContent.

OpenAI API, Claude API and Gemini API use provider keys. Direct ChatGPT and
Google OAuth have separate requirements in [Authentication](AUTHENTICATION.md).
Claude browser handoff copies a prompt for manual use. Codex and Antigravity
agent modes require their installed runtimes. Higgsfield supports tool
discovery or job status only. Ollama and LM Studio require a local model ID.
OpenCode and Custom require a Chat Completions model and trusted endpoint.

Chat offers connected providers and local models. Settings saves choices.
Live text previews cover direct ChatGPT and the three cloud API families.
Only advertised [Claude effort](https://platform.claude.com/docs/en/build-with-claude/effort)
levels from the [model catalog](https://platform.claude.com/docs/en/api/models/list)
are sent via output_config.effort. Auto omits the parameter. Unknown metadata
remains unset. Usage counts are per returned response when available.

History saves successful turns and command summaries locally. Search with
Enter, filter by provider or Gizmo and select a row. Open continues on the
active destination with confirmation if provider or model differs. Duplicate
before revising a draft. Gizmo lets you label a version and artifact reference.
Review displays text only. Export creates a new JSON file. New or /clear
resets the current context. Delete in History removes the stored record.
