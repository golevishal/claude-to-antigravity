import os
from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel, Field

# Define Pydantic Models for Skill Extraction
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


# System Instructions for the LLM
SYSTEM_INSTRUCTIONS = """You are an expert AI systems engineer specializing in agent configuration and skill parsing.
Your task is to analyze unstructured instruction files, custom rule sheets, or markdown documentation and extract a structured representation matching the provided JSON schema.

Follow these strict formatting rules:
1. NAME: Generate a clean kebab-case identifier reflecting the primary topic of the instructions (e.g., 'react-query-best-practices'). Keep it alphanumeric and lowercase.
2. DESCRIPTION: Write a concise, single-sentence summary of the skill's purpose.
3. SYSTEM INSTRUCTIONS: Extract the active directives, guidelines, rules, and behavioral requirements for the agent. Group them logically, keep them actionable, and omit any large code examples or background manuals from this field.
4. EXAMPLES: Extract concrete code snippets, configuration templates, or runnable scripts. Do NOT truncate or abbreviate code. Provide a descriptive title, set the correct language, and suggest a clean relative filename (e.g. 'hooks.ts') if the example could be written to a standalone file.
5. REFERENCES: Extract detailed reference material, API definitions, lists of parameters, and non-procedural knowledge bases that the agent might need to refer to.
6. AMBIGUITY: If the source document is too sparse or ambiguous to confidently populate a field, use an empty list for 'examples' and 'references', and make your best inference for required fields (name, description, system_instructions). Never fabricate technical details that are not present in the source.
"""


class LLMProvider(ABC):
    """Abstract Base Class for LLM providers."""
    
    @abstractmethod
    def extract_skill(self, user_content: str) -> SkillExtraction:
        """Invokes the LLM to extract structured skill data from prompt text."""
        pass


class GeminiProvider(LLMProvider):
    """Gemini client implementation using official google-genai SDK."""
    
    def __init__(self) -> None:
        from google import genai
        # Verify API key presence
        if not os.environ.get("GEMINI_API_KEY"):
            raise ValueError("GEMINI_API_KEY environment variable is not set.")
        self.client = genai.Client()

    def extract_skill(self, user_content: str) -> SkillExtraction:
        from google.genai import types
        response = self.client.models.generate_content(
            model='gemini-2.5-flash',
            contents=user_content,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTIONS,
                response_mime_type="application/json",
                response_schema=SkillExtraction,
            ),
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty response.")
        return SkillExtraction.model_validate_json(response.text)


class OpenAIProvider(LLMProvider):
    """OpenAI client implementation using official openai SDK."""
    
    def __init__(self) -> None:
        from openai import OpenAI
        # Verify API key presence
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY environment variable is not set.")
        self.client = OpenAI()

    def extract_skill(self, user_content: str) -> SkillExtraction:
        response = self.client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                {"role": "user", "content": user_content}
            ],
            response_format=SkillExtraction,
        )
        parsed = response.choices[0].message.parsed
        if parsed is None:
            raise RuntimeError("OpenAI failed to parse the response into the SkillExtraction model.")
        return parsed


class AnthropicProvider(LLMProvider):
    """Anthropic client implementation using official anthropic SDK."""
    
    def __init__(self) -> None:
        from anthropic import Anthropic
        # Verify API key presence
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ValueError("ANTHROPIC_API_KEY environment variable is not set.")
        self.client = Anthropic()

    def extract_skill(self, user_content: str) -> SkillExtraction:
        schema = SkillExtraction.model_json_schema()
        # Clean schema definition to conform to Anthropic tool schema requirements if needed
        # (usually schema is standard draft-07 JSON schema which Anthropic accepts)
        response = self.client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4000,
            system=SYSTEM_INSTRUCTIONS,
            messages=[
                {"role": "user", "content": user_content}
            ],
            tools=[
                {
                    "name": "extract_skill",
                    "description": "Extract a structured skill definition from instructions.",
                    "input_schema": schema
                }
            ],
            tool_choice={"type": "tool", "name": "extract_skill"}
        )
        for content_block in response.content:
            if content_block.type == "tool_use" and content_block.name == "extract_skill":
                return SkillExtraction.model_validate(content_block.input)
        raise RuntimeError("Anthropic failed to call the extract_skill tool.")


def get_llm_provider(name: str) -> LLMProvider:
    """Factory function to retrieve LLM provider instances."""
    name_lower = name.lower()
    if name_lower == "gemini":
        return GeminiProvider()
    elif name_lower == "openai":
        return OpenAIProvider()
    elif name_lower == "anthropic":
        return AnthropicProvider()
    else:
        raise ValueError(f"Unsupported LLM provider: {name}. Supported: gemini, openai, anthropic.")
