# Claude-to-Antigravity Skill & Plugin Converter

This project builds a CLI utility to automate the ingestion and conversion of Claude-compatible resources (MCP servers, project prompts, and custom instructions) from GitHub into native Antigravity plugins and skills.

---

## Technical Specifications & Feedback Integration

### 1. Implementation Language: Python
The CLI will be developed in **Python** (using packages like `click` or `typer` for CLI arguments, and `pydantic` for schema validation). This aligns naturally with the Python-based Google Antigravity SDK ecosystem and allows for straightforward integration, local script validation, and simple packaging.

### 2. Robust Input Handler, Licensing & Re-sync Tracking
* **Configurable Output Path**: Output directories are completely configurable via a `--output-dir` (or `-o`) argument. The tool defaults to standard config paths, but never hardcodes Gemini-specific paths in the binary.
* **License Detection**: Scan the source files for `LICENSE` or `README` declarations. Identify common open-source licenses (MIT, Apache, GPL). Output a warning if no license is found or if a restrictive license is detected.
* **Explicit `--update` & `--force` Semantics**: 
  * The tool uses a `.metadata.json` lockfile to track the upstream Git origin URL, source commit hash, conversion date, and CLI arguments.
  * For **v1**, `--update` performs a **complete destructive overwrite** (re-running the full pipeline from scratch) if and only if the upstream commit hash differs from the one stored in `.metadata.json`.
  * If the destination directory is not empty and no changes are found, the conversion is skipped.
  * The `--force` flag overrides this behavior, forcing a full destructive overwrite regardless of whether the commit hash differs.

### 3. Smart Classification & Confidence Scoring
* Rather than a binary auto-detector, the tool uses a **Confidence Classifier**:
  * **MCP (High Confidence)**: Contains `package.json` with `@modelcontextprotocol/sdk` or Python dependencies referencing `mcp`.
  * **Prompt (High Confidence)**: Contains Markdown files, `.cursorrules`, or `.claudeproj` without executable files or dependencies.
  * **Ambiguous**: Contains both node tooling and prompts. The tool prompts the user interactively. If in a non-TTY/headless CI environment, the tool fails unless a `--yes` (or `-y`) bypass flag is supplied.

### 4. MCP-to-Plugin Pipeline (Phase 1)
* **Antigravity Spec Target**:
  * **Package Metadata**: Generates a standard `plugin.json` containing metadata (name, version, description, license) to register the plugin in Antigravity.
  * **Runtime Integration**: Generates a `startup_wrapper.sh` to launch the MCP server, and generates an illustrative `agent_config.py` snippet.
  * **Snippet Guard & Warning**: The generated `agent_config.py` snippet will include a prominent warning comment pointing to a documentation placeholder:
    ```python
    # WARNING: This snippet is illustrative of how to load this MCP server in the Antigravity SDK.
    # It is not authoritative and may require adjustment if SDK APIs evolve.
    # Please consult the official SDK documentation for details:
    # TODO: Replace with official Antigravity SDK documentation URL
    ```
* **Validation Layer**: Introduces a schema validator to verify the incoming MCP server definition against the target version.
* **Versioning**: Supports a `--mcp-version` flag to specify which version of the MCP protocol or Antigravity target schema to generate files for.

### 5. Prompt-to-Skill Pipeline (Phase 2 - Pluggable LLM)
* **LLM Provider Pluggability**: The LLM engine supports a `--llm-provider` flag (defaulting to `gemini` but supporting `openai`, `anthropic`, or local models) using standard environment variables (e.g., `GEMINI_API_KEY`, `OPENAI_API_KEY`).
* **LLM Cost/Latency & `--dry-run`**:
  * Added a `--dry-run` flag that scans target prompts, estimates token counts, and displays which files would be sent to the LLM without performing any active API requests.
  * Standardizes a CLI progress bar for sequential LLM extractions to provide clear latency feedback.
* **LLM Extraction Engine**: Restructuring unstructured Markdown or text documents into `SKILL.md`, `references/`, and `examples/` is a **mandatory LLM-driven step** utilizing strict JSON schema parsing.

#### Pydantic Schema for Extraction Target
```python
from typing import List, Optional
from pydantic import BaseModel, Field

class ExampleItem(BaseModel):
    title: str = Field(
        description="A descriptive title for this example, showing what capability it demonstrates."
    )
    code_content: str = Field(
        description="The full raw content of the code block, script, template, or configuration."
    )
    language: Optional[str] = Field(
        None, 
        description="The programming or config language name (e.g., python, typescript, json, yaml, shell)."
    )
    filename: Optional[str] = Field(
        None, 
        description="A suggested relative filename for this code block (e.g., 'app.py' or 'manifest.json') if extracted to a standalone file."
    )

class ReferenceItem(BaseModel):
    title: str = Field(
        description="Short title summarizing what this reference covers."
    )
    content: str = Field(
        description="Explanatory text, background context, API documentation, or reference notes."
    )

class SkillExtraction(BaseModel):
    name: str = Field(
        description="A clean, alphanumeric identifier for the skill (kebab-case, e.g., 'swift-ui-best-practices')."
    )
    description: str = Field(
        description="A concise description summarizing the expertise this skill adds to the agent."
    )
    system_instructions: str = Field(
        description="The core rules, directives, guidelines, and behavioral requirements for the agent."
    )
    examples: List[ExampleItem] = Field(
        default_factory=list,
        description="List of concrete code blocks or templates parsed from the source instructions."
    )
    references: List[ReferenceItem] = Field(
        default_factory=list,
        description="List of background reference documents, API specifications, or context manuals."
    )
```

### 6. Scope Limit: Unix-Like Environments First
* **v1 Scope**: Explicitly targeted and validated for Unix-like environments (Linux and macOS). 
* **Windows Support**: Scoped out of the initial release to ensure robust shell startup scripts (`startup_wrapper.sh`). The file structure is designed to use Python's cross-platform `pathlib` internally to make porting to Windows (`startup_wrapper.bat`) seamless in v1.1.

---

## Prior Art & Architectural Distinctions

While tools exist in this ecosystem, they address different targets:
* **`jduncan-rva/skill-porter`**: Specifically bridges **Claude Code** and the **Gemini CLI** (which runs on a Javascript/Node stack). 
* **`saeed-vayghan/gemini-agent-skills`**: Restructures Claude Code configs specifically to the **Gemini CLI agent skill format**.
* **Antigravity Distinctiveness**: The **Google Antigravity SDK** is a **Python development library** rather than an interactive CLI tool. It requires programmatic python configurations (`LocalAgentConfig(mcp_servers=[...], skills_paths=[...])`) and native Python type setups (`types.McpStdioServer`).
* **Prior Art Strategy**: Classification heuristics are informed by patterns established in `skill-porter` and `gemini-agent-skills`; all logic is **reimplemented natively in Python with attribution**. This guarantees a clean, unified Python CLI tool without Node execution subprocess overhead or weird dependency stories.

---

## Proposed Architecture & Workflow

```mermaid
graph TD
    A[Input: GitHub URL / Local Path] --> B[License & Source Analyzer]
    B --> C{Confidence Classifier}
    
    C -->|High Confidence MCP| D[MCP-to-Plugin Pipeline]
    C -->|High Confidence Prompt| E[Prompt-to-Skill Pipeline]
    C -->|Low Confidence / Ambiguous| F[Interactive Selector Fallback]
    F -->|User Selects MCP| D
    F -->|User Selects Prompt| E
    
    subgraph MCP-to-Plugin Pipeline
        D --> D1[Runtime/Dependency Detector: Node/Python/uv]
        D1 --> D2[Parse MCP Schema with Validation Layer]
        D2 --> D3[Generate plugin.json, .metadata.json & startup_wrapper.sh]
        D3 --> D4[Generate illustrative agent_config.py snippet with warnings]
    end
    
    subgraph Prompt-to-Skill Pipeline
        E --> E1[LLM Prompt Extraction Engine --llm-provider / --dry-run]
        E1 --> E2[Structure Generation: SKILL.md with Frontmatter]
        E2 --> E3[Extract Code Blocks to examples/]
        E3 --> E4[Extract Background to references/]
    end
    
    D4 --> G[Output Packager: Configurable Path]
    E4 --> G
    
    G --> H[Antigravity Plugin/Skill Directory]
```

---

## Phased Implementation Plan

```mermaid
gantt
    title Claude-to-Antigravity Converter Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1: Core & MCP
    Project Init & CLI scaffolding (Python/Click) :a1, 2026-05-26, 2d
    Input Handler & License Scanner :a2, after a1, 2d
    MCP Parser & Schema Validation :a3, after a2, 3d
    Phase 1 Verification (Clean & Messy MCPs) :a4, after a3, 2d
    section Phase 2: Skills & Prompts
    LLM System Prompt Design & Extraction Schema :b1, after a4, 3d
    Prompt-to-Skill Extraction Engine :b2, after b1, 3d
    Phase 2 Verification (React/Coding Guides) :b3, after b2, 2d
    section Phase 3: Headless UX, Overwrites & Polish
    CI/Headless Support (--yes, non-TTY) :c1, after b3, 2d
    E2E Integration & Overwrite/Update Checks (--update, --force) :c2, after c1, 2d
    Final Polish, Documentation & Verification :c3, after c2, 2d
```

### Phase 1: MCP-to-Plugin Pipeline (Duration: ~9 Days)
* Establish Python project scaffolding.
* Develop Input Handler, License Scanner, `.metadata.json` tracking, and Configurable Output target logic.
* Implement MCP Parser, Schema Validation layer, `plugin.json` generation, startup wrapper, and snippet generation.
* **Milestone**: Successfully convert standard Node/Python MCP servers to Antigravity plugin directories on Linux/macOS.

### Phase 2: Prompt-to-Skill Pipeline (Duration: ~8 Days)
* **Day 1 Focus: System Prompt Design**: Design and refine the core LLM prompt utilizing the locked `SkillExtraction` schema, and set up the pluggable LLM provider engine (`--llm-provider`) and token-estimating `--dry-run` option.
* Format outputs into YAML-frontmatter-equipped `SKILL.md` structures.
* Populate the `examples/` and `references/` directories dynamically.
* **Milestone**: Successfully convert text-based project instructions into complete Antigravity skill folders.

### Phase 3: Headless UX, Testing & Polish (Duration: ~6 Days)
* Build the interactive selector fallback and handle headless/non-TTY execution (e.g. CLI `--yes` option).
* Add `--force` and `--update` flags leveraging `.metadata.json`.
* Add comprehensive end-to-end integration tests.
* Write user documentation and sample configurations.

---

## Verification Plan

### Automated Tests
* JSON schema validation for generated `plugin.json` and `.metadata.json` configurations.
* Unit tests for License Detection regex and heuristics.
* Mocked LLM responses to test Prompt-to-Skill structuring robustness.

### Manual Verification
* **Clean Targets**:
  1. `sqlite-mcp` (Node-based)
  2. `fetch-webpage-mcp` (Python-based)
* **Messy/Real-World Targets**:
  1. Convert a **multipurpose monorepo** containing multiple subfolders (one with an MCP server, one with standard prompt instructions, and unrelated tests/scripts) to verify classification robustness.
  2. Convert a **poorly organized, freeform markdown prompt file** containing nested examples and unsorted documentation to stress-test the LLM extraction engine.
* Verify each converted resource is successfully recognized by the local Antigravity runtime, loads without schema errors, and functions correctly.
