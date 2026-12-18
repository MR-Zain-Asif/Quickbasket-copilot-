"""Fake chat model for offline unit and integration tests."""

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import Field


class FakeChatModel(BaseChatModel):
    """Scripted fake chat model compatible with LangChain create_agent and structured output."""

    responses: list[Any] = Field(default_factory=list)
    recorded_messages: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)
    call_index: int = 0

    @property
    def _llm_type(self) -> str:
        return "fake-chat-model"

    def _next_raw_response(self) -> Any:
        if self.call_index < len(self.responses):
            item = self.responses[self.call_index]
            self.call_index += 1
            return item
        return "(no more scripted responses)"

    def _to_ai_message(self, item: Any) -> AIMessage:
        if isinstance(item, AIMessage):
            return item
        if isinstance(item, str):
            return AIMessage(content=item)
        if isinstance(item, dict) and ("tool" in item or "name" in item):
            name = item.get("tool") or item["name"]
            args = item.get("args", {})
            call_id = item.get("id", f"call_{self.call_index}")
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": name,
                        "args": args,
                        "id": call_id,
                        "type": "tool_call",
                    }
                ],
            )
        return AIMessage(content=str(item))

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.recorded_messages.append(list(messages))
        ai_message = self._to_ai_message(self._next_raw_response())
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice: Any = None,
        **kwargs: Any,
    ) -> "FakeChatModel":
        """Record bound tools and return self so state is shared in tests."""
        self.bound_tools = list(tools)
        return self

    def with_structured_output(self, schema: type[Any], **kwargs: Any) -> Runnable:
        """Return a Runnable that records input and returns the next scripted structured object."""

        def _invoke(input_val: Any) -> Any:
            if isinstance(input_val, list):
                self.recorded_messages.append(list(input_val))
            elif isinstance(input_val, BaseMessage):
                self.recorded_messages.append([input_val])
            else:
                self.recorded_messages.append([])
            item = self._next_raw_response()
            if isinstance(item, schema):
                return item
            if isinstance(item, dict):
                return schema(**item)
            return item

        return RunnableLambda(_invoke)
