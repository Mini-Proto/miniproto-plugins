# MiniProto

Find wire harness parts, validate supplied wiring and compare prices for custom assemblies. This repository contains client configuration and a shared review skill. MiniProto hosts the tools.

**MiniProto v1.0** uses **Streamable HTTP** at **`https://www.miniproto.com/api/mcp`**. The 10 public catalog, mating-lookup, validation, WireViz export, and pricing tools work with **no authentication** (leave credentials and headers empty); 5 optional OAuth 2.1 account tools (quotes, order status, and engineer RFQs) require explicit sign-in and consent when used. Use this exact endpoint wherever setup asks for a URL. Choose one setup per client to avoid duplicate tools.

## Connect

| Client | Setup |
| --- | --- |
| Claude Code | From the repository root, run `claude --plugin-dir .` to load the [plugin](https://code.claude.com/docs/en/plugins) and skill for a session. For a persistent server alone, run `claude mcp add --transport http miniproto https://www.miniproto.com/api/mcp`. Check `/mcp`. |
| Claude.ai and Cowork | In [Connectors](https://claude.ai/settings/connectors), choose **+ Add → Add custom connector**. Enter MiniProto and the endpoint, continue and select **No sign in**. Add it and enable it in the chat or Cowork session. An organization admin may need to allow the connector. |
| ChatGPT | On the web open **Plugins → + → Add custom MCP server**. Enter MiniProto and the endpoint under **Connection → Server URL**. Choose **No authentication**, review the warning and select **Create as a plugin**. Install from personal or workspace plugins and enable it in chat. [Setup and permissions](https://developers.openai.com/api/docs/guides/custom-mcp-server) |
| Codex | Run `codex mcp add miniproto --url https://www.miniproto.com/api/mcp` and check `codex mcp list`. To add the skill, copy `skills/miniproto-harness` into the project's `.agents/skills/` directory and start a new session. |
| Google Antigravity | From this repository run `agy plugin validate --strict .` then `agy plugin install .`. The [Google manifest](https://antigravity.google/docs/build-plugins/) uses `plugin.json`, `mcp_config.json` and automatic discovery under `skills/`. Check `/mcp`. |
| Cursor | [Install MiniProto in Cursor](https://cursor.com/install-mcp?name=miniproto&config=eyJ1cmwiOiJodHRwczovL3d3dy5taW5pcHJvdG8uY29tL2FwaS9tY3AifQ%3D%3D) and confirm the URL. Or merge the `mcpServers.miniproto` entry from [cursor/mcp.json](cursor/mcp.json) into `.cursor/mcp.json` in your project or `~/.cursor/mcp.json` globally. Enable the server in Tools & MCP. |
| Other MCP clients | Add a remote server named `miniproto`. Select Streamable HTTP, paste the endpoint, select no authentication, connect and list tools. |

A direct MCP connection provides 10 public no-sign-in tools (plus 5 optional OAuth 2.1 account tools for signed-in MiniProto customers). Clients that load only a URL do not automatically install the [review skill](skills/miniproto-harness/SKILL.md). Use the skill separately where supported or follow its confirmation steps manually.

## Try the workflow

For a read-only check, ask “Look up DT06-3S and DT04-4P and show cavity counts and contact roles.” For a wiring review, try [WireViz YAML](examples/sample-wireviz.yml) or [pinout CSV](examples/sample-pinout.csv). Both describe three conductors of 1000 mm each, leaving J2 pin 4 unused. Signals are illustrative. Export a harness pin map first for KiCad board netlists or binary Altium files.

Ask the assistant to inspect the file locally. Approve exactly which fields it may share before any repository-derived lookup or validation. Check the resolved MPNs, cavities, signals, lengths, wire assumptions and quantities before approving pricing. Validation checks the supplied wiring and cannot determine your application pinout.

Pricing creates an anonymous design. Anyone with the ConfigV2 link can open it for seven days. Expired anonymous designs are scheduled for automatic deletion within 24–48 hours after expiry. Keep it private. Review USD prices, quantity breaks and assumptions. No order or payment occurs. Final review, price checks and checkout stay on www.miniproto.com.

[Tool inputs and limits](https://www.miniproto.com/docs/mcp) · [Privacy](https://www.miniproto.com/privacy) · [Terms](https://www.miniproto.com/terms) · [Support](https://www.miniproto.com/contact)

## Validate and package

Use Python 3.10+ with PyYAML and jsonschema 4.10+ installed. Run `python3 scripts/validate.py --build` to create and verify `dist/miniproto-openai-plugin.zip`. Run without `--build` to check an existing archive. Only public schemas are downloaded. For offline checks pass `--schemas DIR` with Google's `plugin.json` and the Registry's `server.schema.json`. Maintainers can pass `--tools FILE` to compare the skill against the server's TypeScript registrations. See the [submission checklist](SUBMISSION_CHECKLIST.md) before upload.

## Official MCP Registry publication

The [descriptor](server.json) declares `com.miniproto/harness` version `1.0.0`. The namespace is controlled by **miniproto.com** even though the service runs on www. Only a domain administrator should perform [DNS authentication](https://modelcontextprotocol.io/registry/authentication).

1. Reuse the existing Ed25519 publishing key if one exists. For first setup, in a secure directory **outside this repository**, use OpenSSL 3 or later. The last line computes the public TXT value.

   ```sh
   umask 077
   test -e key.pem || openssl genpkey -algorithm Ed25519 -out key.pem
   printf 'v=MCPv1; k=ed25519; p=%s\n' "$(openssl pkey -in key.pem -pubout -outform DER | tail -c 32 | openssl base64 -A)"
   ```

2. In the `miniproto.com` zone add **TXT** with host **@** (apex `miniproto.com.`), default TTL and the single value `v=MCPv1; k=ed25519; p=<base64 of the raw 32-byte public key>` from step 1. Use standard Base64 including padding. Leave unrelated TXT records intact. Remove obsolete MCP keys when rotating. Do not use `www` or a selector subdomain.
3. Check `dig +short TXT miniproto.com` for the exact record after propagation. The Registry CLI syntax is `mcp-publisher login dns --domain miniproto.com --private-key <hex-encoded-Ed25519-seed>`. Follow the linked guide on a trusted, isolated machine using the matching 32-byte seed. The placeholder represents private hexadecimal material, distinct from the public TXT value. Keep signing material out of logs, history and this repository.
4. After approval and deployment checks, run `mcp-publisher publish` from this directory. Verify the Registry entry for `com.miniproto/harness` at version `1.0.0`.
