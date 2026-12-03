"""Three-stage, provider-independent orchestration for LONEWOLF AI."""

from app.ai.agents import NEXUS_PROMPT, SENTINEL_PROMPT, SHADOW_PROMPT
from app.ai.contracts import AgentAnalysis, AnalyticsContext, FinalReport
from app.ai.providers import StructuredAIProvider


class MultiAgentOrchestrator:
    """Run analyst -> independent verifier -> report assistant in strict sequence."""

    def __init__(self, provider: StructuredAIProvider) -> None:
        self._provider = provider

    async def create_report(self, context: AnalyticsContext) -> FinalReport:
        data = context.model_dump(mode="json")
        sentinel = await self._provider.generate_structured(
            system_prompt=SENTINEL_PROMPT,
            payload={"analytics": data},
            response_model=AgentAnalysis,
        )
        shadow = await self._provider.generate_structured(
            system_prompt=SHADOW_PROMPT,
            payload={"analytics": data, "sentinel_analysis": sentinel.model_dump(mode="json")},
            response_model=AgentAnalysis,
        )
        if sentinel.agent != "sentinel" or shadow.agent != "shadow":
            raise ValueError("AI provider returned an invalid agent identity")
        return await self._provider.generate_structured(
            system_prompt=NEXUS_PROMPT,
            payload={
                "analytics": data,
                "sentinel_analysis": sentinel.model_dump(mode="json"),
                "shadow_verification": shadow.model_dump(mode="json"),
            },
            response_model=FinalReport,
        )
