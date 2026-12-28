#!/usr/bin/env bash
# Ask Copilot one question that it can only answer through the drone-ground server (milestone M4).
# It gets no shell and no file edits, and runs inside the sandbox, so every number must come from a tool call.
# Afterwards, compare its answer with runs/calls.jsonl.
cd "$(dirname "$0")" || exit 1
unset VIRTUAL_ENV
exec copilot --sandbox --autopilot --max-autopilot-continues 4 \
  --allow-tool='drone-ground' --deny-tool='shell' --deny-tool='write' --disable-builtin-mcps \
  -i "Use the drone-ground tools. With the default settings, which development flight has the largest median direction error, and what is it in degrees? Then inspect that flight and say in two sentences how it fails. Make at most three tool calls. Report only numbers that a tool returned."
