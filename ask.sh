#!/usr/bin/env bash
# Ask Copilot one question that it can only answer through the drone-ground server (milestone M4).
# It gets no shell and no file edits, and runs inside the sandbox, so every number must come from a tool call.
# Afterwards, compare its answer with runs/calls.jsonl.
cd "$(dirname "$0")" || exit 1
unset VIRTUAL_ENV
# --additional-mcp-config loads our server by name: Copilot can skip .mcp.json without saying so.
# In the autopilot menu choose 3 (Manual Approval). Choice 1 turns the sandbox off.
exec copilot --sandbox --additional-mcp-config @.mcp.json \
  --autopilot --max-autopilot-continues 4 \
  --allow-tool='drone-ground' --deny-tool='shell' --deny-tool='write' --disable-builtin-mcps \
  -i "Call the MCP tool run_development_suite from the drone-ground server, with no arguments. Do not use the shell. Which flight has the largest median_deg, and what is it? Then call the MCP tool inspect_flight for that flight, and say in two sentences how it fails. Report only numbers that a tool returned."
