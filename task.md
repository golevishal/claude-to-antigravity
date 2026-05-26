# Claude-to-Antigravity Converter Tasks

## Phase 1: Core & MCP Pipeline
- `[x]` Initialize Python project in `/Users/vishal/Workspace/claude-to-antigravity`
  - `[x]` Scaffolding: `pyproject.toml` (or `setup.py`), `requirements.txt`, directory layout (`src/`, `tests/`)
  - `[x]` CLI structure using `click` or `typer`
- `[x]` Input Handler & Git Clone Helper
  - `[x]` Clone from GitHub URL / Local folder paths
  - `[x]` Output directory custom configurations (`--output-dir`)
- `[x]` License Scanner
  - `[x]` Scan `LICENSE`/`README` and check for MIT/Apache/etc.
  - `[x]` Output warning if no license or restrictive license is found
- `[x]` Confidence Classifier
  - `[x]` Detect MCP vs Prompt vs Ambiguous
  - `[x]` Implement fallback prompt logic for Ambiguous cases
- `[x]` MCP-to-Plugin Pipeline
  - `[x]` Node/Python/uv dependency & runtime detection
  - `[x]` Validate MCP schema (`--mcp-version`)
  - `[x]` Generate `plugin.json` (metadata) and `.metadata.json` (resync tracking)
  - `[x]` Generate `startup_wrapper.sh` execution script
  - `[x]` Generate `agent_config.py` illustrative snippet with SDK documentation warnings
- `[x]` Phase 1 Verification
  - `[x]` Unit tests for license checks and schema validation
  - `[x]` Convert clean Node MCP (`sqlite-mcp`)
  - `[x]` Convert clean Python MCP (`fetch-webpage-mcp`)

## Phase 2: Skills & Prompts Pipeline
- `[x]` LLM Prompt Design & Extraction Schema
  - `[x]` Write detailed LLM prompt utilizing the `SkillExtraction` schema (Pydantic model)
  - `[x]` Implement `--llm-provider` connection (Gemini, OpenAI, Anthropic)
  - `[x]` Implement token-estimating `--dry-run` flag and CLI progress bar
- `[x]` Prompt-to-Skill Engine
  - `[x]` Invoke LLM and extract JSON matching the schema
  - `[x]` Write `SKILL.md` (with frontmatter)
  - `[x]` Write code examples to `examples/`
  - `[x]` Write reference files to `references/`
- `[x]` Phase 2 Verification
  - `[x]` Convert messy freeform prompt guides
  - `[x]` Convert Swift/React coding instructions

## Phase 3: UX, Resync & Polish
- `[x]` CI/Headless CLI UX
  - `[x]` Support piped inputs, non-TTY detection
  - `[x]` Support `--yes` bypass flag
- `[x]` Overwrite & Resync checks
  - `[x]` Read `.metadata.json` lockfile on existing directories
  - `[x]` Enforce `--update` (overwrite if commit hash differs) and `--force` (always overwrite)
- `[x]` Final Polish & End-to-End verification
  - `[x]` Convert mixed-use monorepo stress target
  - `[x]` Document usage guide in `README.md`
