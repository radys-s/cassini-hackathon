@AGENTS.md

## Claude Code specifics

- Skills: `.claude/skills` is a symlink to `.agents/skills`. If the symlink is broken
  (Windows checkout without symlink support), read `.agents/skills/<name>/SKILL.md`
  directly.
- FlyPix MCP server is declared in `.mcp.json`. Approve it when Claude Code asks, and
  have `FLYPIX_API_KEY` exported in the shell that starts Claude.
