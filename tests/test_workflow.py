from app.models import SourceSnippet, TemplateType
from app.services.workflow import AgentWorkflow


class DummyGateway:
    def complete(self, prompt, config, system_prompt):
        return f"system={system_prompt[:12]} prompt={prompt[:40]}"


class DummyRetriever:
    def __init__(self, sources):
        self._sources = sources

    def search(self, query, chunks, model_config, top_k=5):
        return self._sources


def make_source(text: str) -> SourceSnippet:
    return SourceSnippet(
        chunk_id="1",
        file_name="demo.docx",
        source_label="page 1",
        text=text,
        score=0.9,
    )


def test_route_defaults_to_qa():
    workflow = AgentWorkflow(DummyGateway(), DummyRetriever([]))
    assert workflow.route_question("\u8bf7\u603b\u7ed3\u8fd9\u4efd\u6750\u6599\u7684\u91cd\u70b9") == "qa"


def test_minutes_falls_back_to_general_summary_without_agenda_signals():
    sources = [make_source("\u672c\u5468\u5b8c\u6210\u4e86\u8c03\u7814\u548c\u6570\u636e\u6574\u7406\uff0c\u53d1\u73b0\u6d41\u7a0b\u91cc\u6709\u91cd\u590d\u5f55\u5165\u95ee\u9898\u3002")]
    workflow = AgentWorkflow(DummyGateway(), DummyRetriever(sources))
    response = workflow.generate_report("\u751f\u6210\u7eaa\u8981", TemplateType.MINUTES, [], model_config=None)
    assert response.template_used == TemplateType.GENERAL
    assert response.fallback_used is True


def test_minutes_keeps_template_when_structured_signals_exist():
    sources = [make_source("\u4f1a\u8bae\u8bae\u9898\uff1a\u9884\u7b97\u5b89\u6392\u3002\u7ed3\u8bba\uff1a\u672c\u5468\u5148\u63a8\u8fdb\u8bd5\u70b9\u3002\u884c\u52a8\u9879\uff1a\u5f20\u4e09\u8d1f\u8d23\u3002")]
    workflow = AgentWorkflow(DummyGateway(), DummyRetriever(sources))
    response = workflow.generate_report("\u751f\u6210\u7eaa\u8981", TemplateType.MINUTES, [], model_config=None)
    assert response.template_used == TemplateType.MINUTES
    assert response.fallback_used is False
