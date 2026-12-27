# Authentication boundaries

API key fields are masked. Connect checks provider models or an existing
Higgsfield job on a worker. Opt into OS vault storage before connecting.
Reconnect by checking that box and leaving the key blank. Disconnect removes
the saved key and drops local state. Environment variables remain available.
Key rotation and remote revocation happen in the provider console.

Direct [ChatGPT sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)
uses a per-host registration and workspace-bound client. A
3p_login_workspace_scope_denied response occurs during provider authorization.
Use Add account or workspace for a different workspace. If access is denied,
check eligibility and policy with the admin. A Business subscription alone
does not guarantee access. Direct device-code login is unavailable in this
adapter. Codex manages its own separate session.

The [Google desktop flow](https://developers.google.com/identity/protocols/oauth2/native-app)
requires your installed-app JSON, consent and a project eligible for the
[Gemini API](https://ai.google.dev/gemini-api/docs/oauth). Review the broad
cloud-platform scope. A Gemini Pro subscription does not configure API
billing. HTTP 400 alone cannot identify the cause. Check the sanitized
provider code and model access. Claude uses API keys or manual handoff.
No provider passwords, web cookies or private CLI tokens are collected.

Loopback OAuth uses a random port, state, PKCE and exact callback route.
Direct ChatGPT also verifies a signed identity and nonce. [ChatGPT refresh](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions)
and Google refresh use serialized, in-memory grants when issued. Expiry
without refresh or a failed refresh requires reconnecting. Higgsfield
requires fresh authorization. Disconnect is local. Revoke app grants
through the provider account as well. Agent-owned logins persist separately.
