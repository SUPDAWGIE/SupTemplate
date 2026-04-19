# Extra: MCP servers

Wire custom Model Context Protocol (MCP) servers so Claude can call your project's tools directly.

---

## What it does

MCP servers expose tools / prompts / resources to Claude Code at runtime. Examples:

- A "db-query" server that lets Claude run read-only SQL against your project's DB
- An "editor" server that exposes your IDE's symbol search, refactor operations
- A "project-specific" server that wraps domain-specific commands (deployment status, feature-flag toggles)

Without MCP, Claude can only use built-in tools (file I/O, bash, etc.). With MCP, you extend the toolset per project.

---

## Prerequisites

- Claude Code installed
- An MCP server implementation (a script, binary, or HTTP service). If you need to build one, see https://modelcontextprotocol.io for the spec.

---

## Enable

### 1. Copy the example config

```bash
cp .claude/.mcp.json.example .claude/.mcp.json
```

### 2. Register your server

Edit `.claude/.mcp.json`:

**Stdio server (script/binary invoked by Claude Code):**

```json
{
  "mcpServers": {
    "my-server": {
      "command": "node",
      "args": ["./tools/my-mcp-server/index.js"],
      "env": { "MY_API_KEY": "${MY_API_KEY}" }
    }
  }
}
```

**HTTP server (Claude Code connects to a running service):**

```json
{
  "mcpServers": {
    "my-http-server": {
      "type": "http",
      "url": "http://localhost:3000/mcp",
      "headers": { "Authorization": "Bearer ${MY_TOKEN}" }
    }
  }
}
```

Env var substitution uses `${VAR_NAME}` syntax. Put secrets in your shell env (not the JSON).

### 3. Decide: commit `.mcp.json` or not?

- **Commit it** if the server references are project-wide (team shares the config; secrets come from env vars)
- **Don't commit it** if the server is per-developer or references local paths (add `.claude/.mcp.json` to `.gitignore`)

The template's `.gitignore` does NOT ignore `.claude/.mcp.json` by default — add it if you go per-developer.

### 4. Restart Claude Code

MCP config is read on session start.

### 5. Verify

In a Claude session, ask: "What MCP tools do you have?"

Claude should enumerate the tools your server exposes (prefixed with the server name, e.g. `mcp__my-server__query`).

---

## Recommended patterns

- **Narrow tool surfaces.** A server that exposes 3 focused tools is better than one with 30 generic tools
- **Document each tool.** MCP server tool descriptions are what Claude sees to decide when to invoke; write them well
- **Least privilege.** A read-only DB tool is safer than a full SQL-exec tool. Enforce at the server, not in prompts
- **Structured output.** Return JSON / structured data where possible; unstructured text wastes tokens

---

## Adding a new server

1. Implement the server (stdio or HTTP) per the [MCP spec](https://modelcontextprotocol.io)
2. Add entry to `.claude/.mcp.json`
3. Restart Claude Code
4. Test with a prompt that invokes one of its tools

---

## Disable

Remove the server entry from `.claude/.mcp.json`, or delete the file entirely.

---

## Related

- https://docs.claude.com/en/docs/agents/mcp — Claude Code MCP docs
- https://modelcontextprotocol.io — the MCP spec
- `.claude/.mcp.json.example` — the template scaffold
