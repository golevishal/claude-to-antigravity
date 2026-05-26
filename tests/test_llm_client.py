import os
import pytest
from unittest.mock import patch, MagicMock
from claude_to_antigravity.llm_client import (
    SkillExtraction,
    ExampleItem,
    ReferenceItem,
    get_llm_provider,
    GeminiProvider,
    OpenAIProvider,
    AnthropicProvider
)

@pytest.fixture
def sample_skill_data():
    return SkillExtraction(
        name="react-query-best-practices",
        description="Best practices for react query integration.",
        system_instructions="Rule 1: Always use query keys.\nRule 2: Don't fetch unnecessarily.",
        examples=[
            ExampleItem(
                title="Example Query",
                code_content="const query = useQuery('key', fetcher);",
                language="typescript",
                filename="example.ts"
            )
        ],
        references=[
            ReferenceItem(
                title="Query Options",
                content="staleTime: duration to keep data fresh."
            )
        ]
    )

@patch.dict(os.environ, {"GEMINI_API_KEY": "fake_gemini_key"})
@patch("google.genai.Client")
def test_gemini_provider(mock_genai_client, sample_skill_data):
    # Setup mock response
    mock_instance = MagicMock()
    mock_response = MagicMock()
    mock_response.text = sample_skill_data.model_dump_json()
    mock_instance.models.generate_content.return_value = mock_response
    mock_genai_client.return_value = mock_instance
    
    provider = GeminiProvider()
    result = provider.extract_skill("Some user prompt text")
    
    assert result.name == "react-query-best-practices"
    assert result.description == "Best practices for react query integration."
    assert len(result.examples) == 1
    assert result.examples[0].filename == "example.ts"
    mock_instance.models.generate_content.assert_called_once()

@patch.dict(os.environ, {"OPENAI_API_KEY": "fake_openai_key"})
@patch("openai.OpenAI")
def test_openai_provider(mock_openai_client, sample_skill_data):
    mock_instance = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.parsed = sample_skill_data
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_instance.beta.chat.completions.parse.return_value = mock_response
    mock_openai_client.return_value = mock_instance
    
    provider = OpenAIProvider()
    result = provider.extract_skill("Some user prompt text")
    
    assert result.name == "react-query-best-practices"
    assert len(result.references) == 1
    assert result.references[0].title == "Query Options"
    mock_instance.beta.chat.completions.parse.assert_called_once()

@patch.dict(os.environ, {"ANTHROPIC_API_KEY": "fake_anthropic_key"})
@patch("anthropic.Anthropic")
def test_anthropic_provider(mock_anthropic_client, sample_skill_data):
    mock_instance = MagicMock()
    
    # Mock content block for tool use response
    mock_tool_block = MagicMock()
    mock_tool_block.type = "tool_use"
    mock_tool_block.name = "extract_skill"
    mock_tool_block.input = sample_skill_data.model_dump()
    
    mock_response = MagicMock()
    mock_response.content = [mock_tool_block]
    mock_instance.messages.create.return_value = mock_response
    mock_anthropic_client.return_value = mock_instance
    
    provider = AnthropicProvider()
    result = provider.extract_skill("Some user prompt text")
    
    assert result.name == "react-query-best-practices"
    assert result.system_instructions.startswith("Rule 1")
    mock_instance.messages.create.assert_called_once()

def test_get_llm_provider_validation():
    with patch.dict(os.environ, {
        "GEMINI_API_KEY": "fake_gemini_key",
        "OPENAI_API_KEY": "fake_openai_key",
        "ANTHROPIC_API_KEY": "fake_anthropic_key"
    }):
        assert isinstance(get_llm_provider("gemini"), GeminiProvider)
        assert isinstance(get_llm_provider("openai"), OpenAIProvider)
        assert isinstance(get_llm_provider("anthropic"), AnthropicProvider)
        
    with pytest.raises(ValueError):
        get_llm_provider("invalid_provider")
