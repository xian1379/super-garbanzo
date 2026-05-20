from __future__ import annotations

from app.models import ChatResponse, ReportResponse, SourceSnippet, TemplateType
from app.services.model_client import LLMGateway
from app.services.retriever import Retriever


ROUTE_KEYWORDS = {
    "meeting_minutes": [
        "\u4f1a\u8bae",
        "\u7eaa\u8981",
        "\u8bae\u9898",
        "\u884c\u52a8\u9879",
        "minutes",
    ],
    "weekly_report": [
        "\u5468\u62a5",
        "\u65e5\u62a5",
        "\u8fdb\u5c55",
        "\u672c\u5468",
        "weekly",
    ],
}

NO_EVIDENCE_MESSAGE = (
    "\u672a\u627e\u5230\u8db3\u591f\u4f9d\u636e\uff0c\u8bf7\u5148\u4e0a\u4f20\u6587\u6863"
    "\u6216\u6362\u4e00\u4e2a\u66f4\u5177\u4f53\u7684\u95ee\u9898\u3002"
)
NO_REPORT_MESSAGE = (
    "\u5f53\u524d\u6ca1\u6709\u53ef\u7528\u4e8e\u751f\u6210\u603b\u7ed3\u7684\u6750\u6599\uff0c"
    "\u8bf7\u5148\u4e0a\u4f20\u6587\u6863\u3002"
)


class AgentWorkflow:
    def __init__(self, llm_gateway: LLMGateway, retriever: Retriever) -> None:
        self.llm_gateway = llm_gateway
        self.retriever = retriever

    def route_question(self, question: str) -> str:
        lowered = question.lower()
        for route, keywords in ROUTE_KEYWORDS.items():
            if any(keyword in lowered for keyword in keywords):
                return route
        return "qa"

    def answer_question(self, question: str, chunks, model_config, top_k: int = 5) -> ChatResponse:
        route = self.route_question(question)
        sources = self.retriever.search(question, chunks, model_config, top_k=top_k)
        if not sources:
            return ChatResponse(answer=NO_EVIDENCE_MESSAGE, route=route, sources=[])
        prompt = self._qa_prompt(question, sources)
        answer = self.llm_gateway.complete(
            prompt=prompt,
            config=model_config,
            system_prompt=(
                "\u4f60\u662f\u4e00\u4e2a\u4e25\u8c28\u7684\u529e\u516c\u6587\u6863\u52a9\u624b\uff0c"
                "\u53ea\u80fd\u57fa\u4e8e\u68c0\u7d22\u5230\u7684\u6750\u6599\u56de\u7b54\uff0c"
                "\u4e0d\u8981\u7f16\u9020\u4e0d\u5b58\u5728\u7684\u4fe1\u606f\u3002"
            ),
        )
        return ChatResponse(answer=answer.strip(), route=route, sources=sources)

    def generate_report(
        self,
        instruction: str,
        template: TemplateType,
        chunks,
        model_config,
        top_k: int = 8,
    ) -> ReportResponse:
        search_query = self._report_query(instruction, template)
        sources = self.retriever.search(search_query, chunks, model_config, top_k=top_k)
        if not sources:
            return ReportResponse(
                content=NO_REPORT_MESSAGE,
                template_used=TemplateType.GENERAL,
                fallback_used=True,
                sources=[],
            )

        fallback_used = False
        template_to_use = template
        if template in {TemplateType.WEEKLY, TemplateType.MINUTES} and not self._has_structured_signals(sources):
            template_to_use = TemplateType.GENERAL
            fallback_used = True

        prompt = self._report_prompt(instruction, template_to_use, sources, fallback_used)
        content = self.llm_gateway.complete(
            prompt=prompt,
            config=model_config,
            system_prompt=(
                "\u4f60\u662f\u4e00\u4e2a\u529e\u516c\u6587\u6863\u603b\u7ed3\u52a9\u624b\u3002"
                "\u4f18\u5148\u5fe0\u5b9e\u63d0\u53d6\u4e8b\u5b9e\uff1b"
                "\u5f53\u539f\u6587\u7f3a\u5c11\u8bae\u9898\u6216\u4e8b\u9879\u65f6\uff0c"
                "\u4f7f\u7528\u901a\u7528\u603b\u7ed3\u800c\u4e0d\u662f\u7f16\u9020\u7ed3\u6784\u3002"
            ),
        )
        return ReportResponse(
            content=content.strip(),
            template_used=template_to_use,
            fallback_used=fallback_used,
            sources=sources,
        )

    def _has_structured_signals(self, sources: list[SourceSnippet]) -> bool:
        signals = [
            "\u8bae\u9898",
            "\u4e8b\u9879",
            "action",
            "todo",
            "\u5f85\u529e",
            "\u7ed3\u8bba",
            "\u51b3\u8bae",
            "\u8d1f\u8d23\u4eba",
            "\u65f6\u95f4",
            "\u884c\u52a8\u9879",
        ]
        joined = " ".join(source.text.lower() for source in sources)
        return any(signal in joined for signal in signals)

    def _qa_prompt(self, question: str, sources: list[SourceSnippet]) -> str:
        citations = "\n\n".join(
            f"[{idx}] {source.file_name} | {source.source_label}\n{source.text}"
            for idx, source in enumerate(sources, start=1)
        )
        return (
            f"\u95ee\u9898\uff1a{question}\n\n"
            "\u8bf7\u53ea\u4f9d\u636e\u4e0b\u5217\u6750\u6599\u56de\u7b54\uff0c"
            "\u5e76\u5728\u7ed3\u5c3e\u8865\u4e00\u884c"
            "\u201c\u53c2\u8003\u6765\u6e90\uff1a\u201d\u5217\u51fa\u4f7f\u7528\u5230\u7684\u7f16\u53f7\u3002\n\n"
            f"{citations}"
        )

    def _report_query(self, instruction: str, template: TemplateType) -> str:
        template_hint = {
            TemplateType.GENERAL: "\u603b\u7ed3 \u5173\u952e\u5185\u5bb9 \u7ed3\u8bba \u98ce\u9669 \u6570\u636e",
            TemplateType.WEEKLY: "\u5468\u62a5 \u8fdb\u5c55 \u98ce\u9669 \u5f85\u529e \u8ba1\u5212",
            TemplateType.MINUTES: "\u4f1a\u8bae \u7eaa\u8981 \u7ed3\u8bba \u884c\u52a8\u9879 \u8d1f\u8d23\u4eba",
        }[template]
        return f"{instruction} {template_hint}"

    def _report_prompt(
        self,
        instruction: str,
        template: TemplateType,
        sources: list[SourceSnippet],
        fallback_used: bool,
    ) -> str:
        context = "\n\n".join(
            f"{source.file_name} | {source.source_label}\n{source.text}"
            for source in sources
        )
        if template == TemplateType.WEEKLY:
            format_hint = (
                "\u8f93\u51fa\u7ed3\u6784\uff1a"
                "1. \u672c\u5468\u91cd\u70b9 "
                "2. \u8fdb\u5c55\u4e0e\u7ed3\u679c "
                "3. \u98ce\u9669\u4e0e\u95ee\u9898 "
                "4. \u4e0b\u5468\u8ba1\u5212\u3002"
            )
        elif template == TemplateType.MINUTES:
            format_hint = (
                "\u8f93\u51fa\u7ed3\u6784\uff1a"
                "1. \u4f1a\u8bae\u4e3b\u9898 "
                "2. \u5173\u952e\u8ba8\u8bba "
                "3. \u7ed3\u8bba "
                "4. \u884c\u52a8\u9879\u3002"
            )
        else:
            prefix = (
                "\u4ee5\u4e0b\u5185\u5bb9\u4e3a\u6839\u636e\u6750\u6599\u5f52\u7eb3\u751f\u6210\u7684\u901a\u7528\u6587\u6863\u603b\u7ed3\u3002"
                if fallback_used
                else "\u8bf7\u751f\u6210\u901a\u7528\u6587\u6863\u603b\u7ed3\u3002"
            )
            format_hint = (
                f"{prefix} "
                "\u8f93\u51fa\u7ed3\u6784\uff1a"
                "1. \u6838\u5fc3\u5185\u5bb9 "
                "2. \u5173\u952e\u6570\u636e/\u4e8b\u5b9e "
                "3. \u98ce\u9669\u6216\u95ee\u9898 "
                "4. \u540e\u7eed\u5efa\u8bae\u3002"
            )
        return f"\u7528\u6237\u9700\u6c42\uff1a{instruction}\n\n{format_hint}\n\n\u6750\u6599\uff1a\n{context}"
