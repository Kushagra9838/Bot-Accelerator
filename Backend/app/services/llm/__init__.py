from app.services.llm.base import (
    ChatClient,
    ChatResult,
    ChatSettings,
    ChatTurn,
    LLMError,
    StreamEvent,
    TextDelta,
    ToolCall,
    ToolResult,
    ToolRound,
    ToolSpec,
    ToolUse,
    merge_turns,
)


def get_chat_client(provider: str, api_key: str) -> ChatClient:
    """Factory for the bot's chat provider. Tests replace this with a fake."""
    if provider == "anthropic":
        from app.services.llm.anthropic_client import AnthropicChatClient

        return AnthropicChatClient(api_key)
    if provider == "openai":
        from app.services.llm.openai_client import OpenAIChatClient

        return OpenAIChatClient(api_key)
    if provider == "google":
        from app.services.llm.gemini_client import GeminiChatClient

        return GeminiChatClient(api_key)
    if provider == "xai":
        from app.services.llm.openai_client import XAIChatClient

        return XAIChatClient(api_key)
    raise ValueError(f"Unsupported chat provider: {provider}")


__all__ = [
    "ChatClient",
    "ChatResult",
    "ChatSettings",
    "ChatTurn",
    "LLMError",
    "StreamEvent",
    "TextDelta",
    "ToolCall",
    "ToolResult",
    "ToolRound",
    "ToolSpec",
    "ToolUse",
    "get_chat_client",
    "merge_turns",
]
