#!/usr/bin/env node
/**
 * AiToEarn MCP 桥接脚本（供 Python 调度器调用）
 * 用法: node mcp_bridge.mjs <apiKey> <baseUrl> <toolName> [jsonArgs]
 */
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const [apiKey, baseUrl, toolName, argsJson = "{}"] = process.argv.slice(2);

if (!apiKey || !baseUrl || !toolName) {
  console.error(
    JSON.stringify({
      ok: false,
      error: "Usage: node mcp_bridge.mjs <apiKey> <baseUrl> <toolName> [jsonArgs]",
    })
  );
  process.exit(1);
}

let args;
try {
  args = JSON.parse(argsJson);
} catch (error) {
  console.error(JSON.stringify({ ok: false, error: `Invalid JSON args: ${error.message}` }));
  process.exit(1);
}

const transport = new StreamableHTTPClientTransport(new URL(`${baseUrl}/unified/mcp`), {
  requestInit: { headers: { "x-api-key": apiKey } },
});

const client = new Client({ name: "auto-earn-bot", version: "1.0.0" });

try {
  await client.connect(transport);
  const result = await client.callTool({ name: toolName, arguments: args });
  console.log(JSON.stringify({ ok: true, result }));
} catch (error) {
  console.error(
    JSON.stringify({
      ok: false,
      error: error instanceof Error ? error.message : String(error),
    })
  );
  process.exit(1);
} finally {
  await client.close().catch(() => undefined);
}