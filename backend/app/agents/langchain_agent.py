from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict, List, Optional

from app.core.config import Settings

logger = logging.getLogger(__name__)

try:
    from langchain.agents import AgentExecutor, create_tool_calling_agent
    from langchain.memory import ConversationBufferWindowMemory
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_core.tools import BaseTool
    from langchain_openai import ChatOpenAI

    LANGCHAIN_ENABLED = True
except Exception:  # pragma: no cover - import compatibility fallback
    LANGCHAIN_ENABLED = False
    BaseTool = Any  # type: ignore[misc,assignment]


FallbackCallable = Callable[[str], Dict[str, Any]]


class ToolEnabledAgent:
    def __init__(
        self,
        *,
        name: str,
        system_prompt: str,
        tools: List[BaseTool],
        settings: Settings,
        fallback: FallbackCallable,
    ) -> None:
        self.name = name
        self.settings = settings
        self.fallback = fallback
        self.executor: Optional["AgentExecutor"] = None

        if LANGCHAIN_ENABLED and settings.llm_enabled:
            try:
                llm = ChatOpenAI(
                    model=settings.llm_model,
                    temperature=0.0,
                    api_key=settings.openai_api_key,
                )
                prompt = ChatPromptTemplate.from_messages(
                    [
                        ("system", system_prompt),
                        MessagesPlaceholder(variable_name="chat_history"),
                        ("human", "{input}"),
                        MessagesPlaceholder(variable_name="agent_scratchpad"),
                    ]
                )
                agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=prompt)
                memory = ConversationBufferWindowMemory(
                    k=settings.memory_window,
                    memory_key="chat_history",
                    return_messages=True,
                )
                self.executor = AgentExecutor(
                    agent=agent,
                    tools=tools,
                    memory=memory,
                    verbose=settings.app_debug,
                    handle_parsing_errors=True,
                    max_iterations=3,
                )
                logger.info("LangChain tool-calling enabled for agent '%s'.", self.name)
            except Exception as exc:  # pragma: no cover - external service
                logger.warning(
                    "LangChain setup failed for agent '%s', falling back to deterministic path: %s",
                    self.name,
                    exc,
                )
                self.executor = None
        else:
            logger.info(
                "Agent '%s' running in deterministic mode (LLM disabled or unavailable).",
                self.name,
            )

    async def run(self, text_input: str) -> Dict[str, Any]:
        if self.executor is None:
            return self.fallback(text_input)

        try:
            if hasattr(self.executor, "ainvoke"):
                result = await self.executor.ainvoke({"input": text_input})
            else:
                result = await asyncio.to_thread(self.executor.invoke, {"input": text_input})

            output = result.get("output", "") if isinstance(result, dict) else str(result)
            return {"raw_output": output}
        except Exception as exc:  # pragma: no cover - external service
            logger.warning("Agent '%s' runtime failed, fallback applied: %s", self.name, exc)
            return self.fallback(text_input)
