from __future__ import annotations

import json
import os
from io import BytesIO
from typing import Any

import requests
import streamlit as st
from docx import Document
from docx.shared import Pt
from streamlit_js_eval import streamlit_js_eval

from app.models import ModelConfig, TemplateType


def resolve_api_url() -> str:
    env_value = os.getenv("DOCUMENT_AGENT_API_URL")
    if env_value:
        return env_value
    try:
        return st.secrets.get("api_url", "http://127.0.0.1:8000")
    except Exception:
        return "http://127.0.0.1:8000"


API_URL = resolve_api_url()

PROVIDER_PRESETS = {
    "DeepSeek": {
        "provider": "deepseek",
        "base_url": "https://api.deepseek.com",
        "chat_model": "deepseek-chat",
        "embedding_model": "",
    },
    "Kimi": {
        "provider": "kimi",
        "base_url": "https://api.moonshot.ai/v1",
        "chat_model": "moonshot-v1-8k",
        "embedding_model": "",
    },
    "Qwen": {
        "provider": "qwen",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "chat_model": "qwen-plus",
        "embedding_model": "text-embedding-v4",
    },
    "OpenAI": {
        "provider": "openai",
        "base_url": "https://api.openai.com/v1",
        "chat_model": "gpt-4.1-mini",
        "embedding_model": "text-embedding-3-small",
    },
    "Custom": {
        "provider": "custom",
        "base_url": "",
        "chat_model": "",
        "embedding_model": "",
    },
}

PROVIDER_OPTION_LABELS = {
    "DeepSeek": "DeepSeek",
    "Kimi": "Kimi",
    "Qwen": "千问",
    "OpenAI": "OpenAI",
    "Custom": "自定义 OpenAI 兼容接口",
}

TEMPLATE_LABELS = {
    TemplateType.GENERAL.value: "通用文档总结",
    TemplateType.WEEKLY.value: "周报",
    TemplateType.MINUTES.value: "会议纪要",
}

ROUTE_LABELS = {
    "qa": "文档问答",
    "weekly_report": "周报路由",
    "meeting_minutes": "纪要路由",
}


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Noto+Sans+SC:wght@400;500;700&display=swap');
        :root {
            --bg: #0a0c0f;
            --bg-soft: #11151b;
            --bg-panel: rgba(17, 21, 27, 0.88);
            --bg-card: rgba(21, 26, 34, 0.92);
            --line: rgba(255, 255, 255, 0.10);
            --line-strong: rgba(255, 255, 255, 0.16);
            --ink: #f5f7fb;
            --muted: #a4adba;
            --accent: #3fd0a8;
            --accent-2: #ff9b57;
            --accent-3: #7ea6ff;
            --danger: #f26b6b;
            --shadow: 0 24px 70px rgba(0, 0, 0, 0.45);
        }
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(63, 208, 168, 0.16), transparent 26%),
                radial-gradient(circle at 85% 10%, rgba(126, 166, 255, 0.15), transparent 22%),
                radial-gradient(circle at 50% 100%, rgba(255, 155, 87, 0.08), transparent 20%),
                linear-gradient(180deg, #07090c 0%, #0b1015 100%);
            color: var(--ink);
            font-family: "Noto Sans SC", sans-serif;
        }
        .block-container {
            max-width: 1240px;
            padding-top: 1.35rem;
            padding-bottom: 3rem;
        }
        h1, h2, h3 {
            font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
            color: var(--ink);
            letter-spacing: -0.02em;
        }
        p, label, .stMarkdown, div, span {
            color: inherit;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(10,12,15,0.98), rgba(14,18,24,0.98));
            border-right: 1px solid var(--line);
        }
        [data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
        }
        [data-testid="stSidebar"] * {
            color: var(--ink);
        }
        div[data-testid="stMetric"] {
            background: rgba(17, 21, 27, 0.82);
            border: 1px solid var(--line);
            border-radius: 22px;
            padding: 0.85rem 1rem;
            box-shadow: 0 12px 30px rgba(0, 0, 0, 0.24);
        }
        .hero-shell {
            border: 1px solid var(--line);
            border-radius: 30px;
            padding: 2rem;
            background: linear-gradient(135deg, rgba(17, 21, 27, 0.97), rgba(13, 16, 22, 0.95));
            box-shadow: var(--shadow);
            margin-bottom: 1.2rem;
            position: relative;
            overflow: hidden;
        }
        .hero-shell::before {
            content: "";
            position: absolute;
            inset: -20% auto auto -8%;
            width: 240px;
            height: 240px;
            background: radial-gradient(circle, rgba(63, 208, 168, 0.12), transparent 70%);
            pointer-events: none;
        }
        .hero-kicker {
            display: inline-flex;
            padding: 0.35rem 0.7rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 700;
            color: var(--accent);
            background: rgba(63, 208, 168, 0.10);
            border: 1px solid rgba(63, 208, 168, 0.12);
        }
        .hero-title {
            margin: 0.85rem 0 0.6rem 0;
            font-size: clamp(2rem, 4vw, 3.4rem);
            line-height: 0.96;
        }
        .hero-subtitle {
            max-width: 880px;
            font-size: 1.02rem;
            line-height: 1.8;
            color: var(--muted);
        }
        .chip-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.65rem;
            margin-top: 0.95rem;
        }
        .chip {
            padding: 0.45rem 0.75rem;
            border-radius: 999px;
            background: rgba(255,255,255,0.04);
            border: 1px solid rgba(255,255,255,0.08);
            font-size: 0.9rem;
            color: #d9e2ee;
        }
        .feature-card,
        .panel-card,
        .result-card,
        .source-card,
        .doc-card,
        .empty-state {
            border-radius: 24px;
            border: 1px solid var(--line);
            background: var(--bg-card);
            box-shadow: 0 14px 40px rgba(0, 0, 0, 0.28);
        }
        .feature-card {
            padding: 1.2rem 1.15rem 1rem 1.15rem;
            min-height: 168px;
        }
        .feature-card p,
        .panel-copy,
        .doc-meta,
        .source-meta,
        .empty-state {
            color: var(--muted);
            line-height: 1.75;
        }
        .panel-card {
            padding: 1.2rem;
            margin-top: 0.25rem;
            background: var(--bg-panel);
        }
        .panel-title {
            margin: 0 0 0.25rem 0;
            font-size: 1.14rem;
            font-weight: 700;
            color: var(--ink);
        }
        .tip-callout {
            border-left: 4px solid var(--accent-2);
            background: rgba(255, 155, 87, 0.08);
            border-radius: 16px;
            padding: 0.95rem 1rem;
            color: #ffd7bb;
            line-height: 1.75;
            margin: 0.4rem 0 0.75rem 0;
        }
        .result-card {
            padding: 1.15rem 1.2rem;
            background: linear-gradient(180deg, rgba(19, 24, 31, 0.98), rgba(14, 18, 24, 0.96));
        }
        .result-label {
            font-size: 0.82rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--accent);
            font-weight: 700;
            margin-bottom: 0.35rem;
        }
        .source-card {
            padding: 0.95rem 1rem;
            margin-bottom: 0.8rem;
            background: rgba(15, 19, 25, 0.96);
        }
        .source-meta {
            font-size: 0.84rem;
            margin-bottom: 0.45rem;
            color: #92a0b2;
        }
        .empty-state {
            padding: 1rem 1.1rem;
            background: rgba(15, 19, 25, 0.78);
        }
        .doc-card {
            padding: 1rem 1.05rem;
            background:
                linear-gradient(160deg, rgba(18, 23, 31, 0.98), rgba(12, 16, 22, 0.95));
            position: relative;
            overflow: hidden;
            min-height: 142px;
        }
        .doc-card::after {
            content: "";
            position: absolute;
            inset: auto -18px -18px auto;
            width: 92px;
            height: 92px;
            background: radial-gradient(circle, rgba(126, 166, 255, 0.14), transparent 70%);
            pointer-events: none;
        }
        .doc-kicker {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            font-size: 0.78rem;
            font-weight: 700;
            color: var(--accent-3);
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin-bottom: 0.55rem;
        }
        .doc-name {
            font-size: 1rem;
            font-weight: 700;
            color: var(--ink);
            line-height: 1.45;
            word-break: break-all;
        }
        .doc-meta {
            font-size: 0.88rem;
            margin-top: 0.25rem;
        }
        .doc-meta strong {
            color: #d7e1ee;
            font-weight: 700;
        }
        .doc-pill-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-top: 0.8rem;
        }
        .doc-pill {
            padding: 0.34rem 0.58rem;
            border-radius: 999px;
            border: 1px solid rgba(255,255,255,0.08);
            background: rgba(255,255,255,0.04);
            color: #dbe4ef;
            font-size: 0.78rem;
        }
        .delete-wrap {
            margin-top: 0.45rem;
        }
        .stButton > button,
        .stDownloadButton > button {
            border-radius: 16px;
            border: none;
            color: white;
            font-weight: 700;
            min-height: 2.9rem;
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.22);
        }
        .stButton > button {
            background: linear-gradient(135deg, #1da884, #12725c);
        }
        .stDownloadButton > button {
            background: linear-gradient(135deg, #ff9b57, #cf6b2a);
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.55rem;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 999px;
            padding: 0.55rem 1rem;
            background: rgba(255,255,255,0.04);
            border: 1px solid rgba(255,255,255,0.08);
            color: var(--ink);
        }
        .stTabs [aria-selected="true"] {
            background: rgba(63, 208, 168, 0.12);
            color: var(--accent);
        }
        [data-testid="stAlertContainer"] {
            color: var(--ink);
        }
        [data-testid="stAlertContainer"] [role="alert"] {
            border-radius: 18px;
            border: 1px solid var(--line-strong);
            background: rgba(14, 18, 24, 0.92);
        }
        [data-testid="stAlertContainer"] p {
            color: var(--ink) !important;
        }
        .stTextInput label,
        .stTextArea label,
        .stSelectbox label,
        .stFileUploader label,
        .stExpander label {
            color: var(--ink) !important;
        }
        [data-baseweb="input"],
        [data-baseweb="base-input"],
        textarea,
        input {
            color: var(--ink) !important;
        }
        [data-baseweb="select"] > div,
        textarea,
        .stTextInput input {
            background: rgba(13, 17, 23, 0.96) !important;
            border: 1px solid rgba(255,255,255,0.08) !important;
            color: var(--ink) !important;
        }
        .stExpander {
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 18px;
            background: rgba(14, 18, 24, 0.72);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def local_storage_component(key: str) -> dict[str, Any] | None:
    result = streamlit_js_eval(
        js_expressions=f"localStorage.getItem({json.dumps(key)})",
        key=f"read-{key}",
    )
    if not result:
        return None
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        return None


def save_config_to_browser() -> None:
    payload = {
        "provider_label": st.session_state["provider_select"],
        "provider_key": st.session_state["provider_key"],
        "provider": st.session_state["provider"],
        "base_url": st.session_state["base_url"],
        "api_key": st.session_state["api_key"],
        "chat_model": st.session_state["chat_model"],
        "embedding_model": st.session_state["embedding_model"],
    }
    streamlit_js_eval(
        js_expressions=(
            f"localStorage.setItem('document-agent-model-config', {json.dumps(json.dumps(payload, ensure_ascii=False))})"
        ),
        key="write-model-config",
    )


def hydrate_model_config() -> None:
    saved = local_storage_component("document-agent-model-config")
    if saved and not st.session_state.get("model_config_hydrated"):
        provider_key = saved.get("provider_key", "DeepSeek")
        if provider_key not in PROVIDER_PRESETS:
            provider_key = "DeepSeek"
        st.session_state.update(
            {
                "provider_key": provider_key,
                "provider_select": PROVIDER_OPTION_LABELS[provider_key],
                "provider": saved.get("provider", PROVIDER_PRESETS[provider_key]["provider"]),
                "base_url": saved.get("base_url", PROVIDER_PRESETS[provider_key]["base_url"]),
                "api_key": saved.get("api_key", ""),
                "chat_model": saved.get("chat_model", PROVIDER_PRESETS[provider_key]["chat_model"]),
                "embedding_model": saved.get("embedding_model", PROVIDER_PRESETS[provider_key]["embedding_model"]),
                "model_config_hydrated": True,
            }
        )


def initialize_state() -> None:
    defaults = PROVIDER_PRESETS["DeepSeek"]
    st.session_state.setdefault("provider_key", "DeepSeek")
    st.session_state.setdefault("provider_select", PROVIDER_OPTION_LABELS["DeepSeek"])
    st.session_state.setdefault("provider", defaults["provider"])
    st.session_state.setdefault("base_url", defaults["base_url"])
    st.session_state.setdefault("api_key", "")
    st.session_state.setdefault("chat_model", defaults["chat_model"])
    st.session_state.setdefault("embedding_model", defaults["embedding_model"])
    st.session_state.setdefault("last_chat", None)
    st.session_state.setdefault("last_report", None)


def apply_provider_preset(selected_key: str) -> None:
    preset = PROVIDER_PRESETS[selected_key]
    st.session_state["provider_key"] = selected_key
    st.session_state["provider_select"] = PROVIDER_OPTION_LABELS[selected_key]
    st.session_state["provider"] = preset["provider"]
    st.session_state["base_url"] = preset["base_url"]
    st.session_state["chat_model"] = preset["chat_model"]
    st.session_state["embedding_model"] = preset["embedding_model"]


def current_config() -> ModelConfig:
    return ModelConfig(
        provider=st.session_state["provider"],
        base_url=st.session_state["base_url"],
        api_key=st.session_state["api_key"],
        chat_model=st.session_state["chat_model"],
        embedding_model=st.session_state["embedding_model"],
    )


def build_docx_bytes(title: str, body: str, sources: list[dict[str, Any]] | None = None) -> bytes:
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.5)

    heading = document.add_heading(title, level=1)
    heading.runs[0].font.name = "Microsoft YaHei"

    for block in [part.strip() for part in body.split("\n") if part.strip()]:
        paragraph = document.add_paragraph(block)
        paragraph.style = document.styles["Normal"]

    if sources:
        document.add_heading("来源片段", level=2)
        for source in sources:
            paragraph = document.add_paragraph(style=document.styles["Normal"])
            paragraph.add_run(f"{source['file_name']} | {source['source_label']}").bold = True
            paragraph.add_run(f"\n{source['text']}")

    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def api_post(path: str, json_payload: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(f"{API_URL}{path}", json=json_payload, timeout=120)
    response.raise_for_status()
    return response.json()


def api_get(path: str) -> Any:
    response = requests.get(f"{API_URL}{path}", timeout=30)
    response.raise_for_status()
    return response.json()


def api_delete(path: str) -> dict[str, Any]:
    response = requests.delete(f"{API_URL}{path}", timeout=60)
    response.raise_for_status()
    return response.json()


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("## 模型配置")
        st.caption("默认只需要选择平台并填写 API 密钥。")

        label_to_key = {label: key for key, label in PROVIDER_OPTION_LABELS.items()}
        selected_label = st.selectbox(
            "平台",
            list(PROVIDER_OPTION_LABELS.values()),
            index=list(PROVIDER_OPTION_LABELS).index(st.session_state["provider_key"]),
        )
        selected_key = label_to_key[selected_label]
        if selected_key != st.session_state.get("provider_key"):
            apply_provider_preset(selected_key)

        st.text_input("API 密钥", type="password", key="api_key", placeholder="sk-...")

        with st.expander("高级设置", expanded=False):
            st.caption("只有在需要覆盖默认接入地址或模型时，才需要修改这里。")
            st.text_input("Base URL", key="base_url", placeholder="https://api.openai.com/v1")
            st.text_input("对话模型", key="chat_model")
            st.text_input("向量模型", key="embedding_model", placeholder="留空时使用关键词检索兜底")

        if st.button("保存到浏览器本地", use_container_width=True):
            save_config_to_browser()
            st.success("已保存到当前浏览器本地。")

        st.info("API 密钥只保存在当前浏览器本地；服务端不会持久化保存。")
        st.markdown("---")
        st.markdown("### 使用建议")
        st.markdown(
            """
            - 先选平台并填写 API 密钥
            - 再上传 Word / Excel / PDF
            - 问答适合展示来源定位
            - 周报、纪要适合展示 Agent 路由
            - 材料不规范时会自动回退到通用总结
            """
        )


def render_hero(doc_count: int) -> None:
    st.markdown(
        f"""
        <section class="hero-shell">
            <div class="hero-kicker">Document Workspace</div>
            <h1 class="hero-title">文档AGENT</h1>
            <p class="hero-subtitle">
                当前已索引 <strong>{doc_count}</strong> 份文档。上传材料后，可以直接问答、生成总结或导出结果。
            </p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_feature_cards() -> None:
    col1, col2, col3 = st.columns(3, gap="large")
    with col1:
        st.markdown(
            """
            <section class="feature-card">
                <h3>1. 轻量 Agent</h3>
                <p>先判断当前请求是问答、周报、纪要还是通用总结，再调用对应链路，而不是把所有请求都塞进同一种 Prompt。</p>
            </section>
            """,
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """
            <section class="feature-card">
                <h3>2. 可解释 RAG</h3>
                <p>文档先切块、再检索，回答附带来源片段。即使没有 embedding，也会自动切到关键词检索兜底。</p>
            </section>
            """,
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            """
            <section class="feature-card">
                <h3>3. 演示稳定</h3>
                <p>原文缺少议题、事项或行动项时，系统会自动降级为通用文档总结，避免演示时因为材料不规范而失败。</p>
            </section>
            """,
            unsafe_allow_html=True,
        )


def render_stats(docs: list[dict[str, Any]]) -> None:
    chunk_total = sum(doc["chunk_count"] for doc in docs) if docs else 0
    m1, m2, m3 = st.columns(3)
    with m1:
        st.metric("已索引文档", len(docs))
    with m2:
        st.metric("文本片段", chunk_total)
    with m3:
        st.metric("当前平台", st.session_state["provider_select"])


def render_document_list(docs: list[dict[str, Any]]) -> None:
    if not docs:
        st.markdown('<div class="empty-state">还没有已索引文档。先上传几份材料，把这个 Demo 变成真正可演示的文档工作台。</div>', unsafe_allow_html=True)
        return

    st.markdown("### 已索引文档")
    for document in docs:
        card_col, action_col = st.columns([0.82, 0.18], gap="small")
        with card_col:
            st.markdown(
                f"""
                <section class="doc-card">
                    <div class="doc-kicker">Indexed Document</div>
                    <div class="doc-name">{document['file_name']}</div>
                    <div class="doc-meta">
                        类型 <strong>{document['file_type']}</strong> ·
                        片段 <strong>{document['chunk_count']}</strong>
                    </div>
                    <div class="doc-pill-row">
                        <span class="doc-pill">ID {document['document_id'][:10]}</span>
                        <span class="doc-pill">本地持久化</span>
                    </div>
                </section>
                """,
                unsafe_allow_html=True,
            )
        with action_col:
            st.markdown('<div class="delete-wrap"></div>', unsafe_allow_html=True)
            if st.button("删除", key=f"delete-{document['document_id']}", use_container_width=True):
                try:
                    payload = api_delete(f"/documents/{document['document_id']}")
                    st.success(f"已删除 {payload['deleted_file_name']}")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


def render_upload_panel(docs: list[dict[str, Any]]) -> None:
    st.markdown(
        """
        <section class="panel-card">
            <div class="panel-title">文档接入</div>
            <p class="panel-copy">上传后会立即切块；如果当前平台提供向量模型，就建立向量索引，否则自动使用关键词检索兜底。</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    uploads = st.file_uploader(
        "拖入或选择文件",
        type=["docx", "xlsx", "xlsm", "xltx", "xltm", "pdf"],
        accept_multiple_files=True,
        label_visibility="collapsed",
    )
    if st.button("开始索引文档", use_container_width=True):
        try:
            config = current_config()
            files = [("files", (item.name, item.getvalue(), item.type or "application/octet-stream")) for item in uploads or []]
            data = {
                "provider": config.provider,
                "base_url": config.base_url,
                "api_key": config.api_key,
                "chat_model": config.chat_model,
                "embedding_model": config.embedding_model,
            }
            response = requests.post(f"{API_URL}/ingest", files=files, data=data, timeout=180)
            response.raise_for_status()
            payload = response.json()
            st.success(f"新增索引 {len(payload['documents'])} 份文档，生成 {payload['chunks_indexed']} 个检索片段。")
            st.rerun()
        except Exception as exc:
            st.error(str(exc).replace("sk-", "sk-***"))

    st.markdown(
        '<div class="tip-callout">推荐演示素材：1 份方案文档 + 1 份数据表 + 1 份汇报 PDF。这样最容易看出问答、检索和总结的价值。</div>',
        unsafe_allow_html=True,
    )
    render_document_list(docs)


def render_sources(sources: list[dict[str, Any]]) -> None:
    if not sources:
        return
    st.markdown("### 来源片段")
    for source in sources:
        st.markdown(
            f"""
            <section class="source-card">
                <div class="source-meta">{source['file_name']} · {source['source_label']} · 相关度 {source['score']:.3f}</div>
                <div>{source['text']}</div>
            </section>
            """,
            unsafe_allow_html=True,
        )


def render_export_button(title: str, body: str, sources: list[dict[str, Any]], button_key: str, file_stem: str) -> None:
    docx_bytes = build_docx_bytes(title, body, sources)
    st.download_button(
        "导出为 Word",
        data=docx_bytes,
        file_name=f"{file_stem}.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        key=button_key,
        use_container_width=True,
    )


def render_qa_panel() -> None:
    st.markdown(
        """
        <section class="panel-card">
            <div class="panel-title">问答模式</div>
            <p class="panel-copy">适合展示 RAG：输入一个跨文档问题，查看回答和来源片段是否对应得上。</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    question = st.text_area(
        "输入问题",
        placeholder="例如：这批材料里最重要的结论是什么？项目当前最大的风险是什么？",
        label_visibility="collapsed",
        height=120,
    )
    if st.button("开始问答", key="run_qa", use_container_width=True):
        try:
            st.session_state["last_chat"] = api_post(
                "/chat",
                {
                    "question": question,
                    "model_config": current_config().model_dump(),
                    "top_k": 5,
                },
            )
        except Exception as exc:
            st.error(str(exc).replace("sk-", "sk-***"))

    result = st.session_state.get("last_chat")
    if result:
        st.markdown(
            f"""
            <section class="result-card">
                <div class="result-label">{ROUTE_LABELS.get(result['route'], result['route'])}</div>
                <div>{result['answer']}</div>
            </section>
            """,
            unsafe_allow_html=True,
        )
        render_export_button("文档问答结果", result["answer"], result["sources"], "download-qa", "文档问答结果")
        render_sources(result["sources"])


def render_report_panel() -> None:
    st.markdown(
        """
        <section class="panel-card">
            <div class="panel-title">生成模式</div>
            <p class="panel-copy">这里更能体现 Agent 的价值：根据你的目标选择模板，如果材料结构不够清晰，系统会自动回退到通用总结。</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    template = st.selectbox(
        "输出模板",
        options=[item.value for item in TemplateType],
        format_func=lambda value: TEMPLATE_LABELS[value],
    )
    instruction = st.text_area(
        "生成要求",
        value="请根据材料生成一份清晰、可汇报的总结。",
        placeholder="例如：请生成适合给导师汇报的本周进展总结。",
        height=120,
    )
    if st.button("开始生成", key="run_report", use_container_width=True):
        try:
            st.session_state["last_report"] = api_post(
                "/generate-report",
                {
                    "instruction": instruction,
                    "template": template,
                    "model_config": current_config().model_dump(),
                    "top_k": 8,
                },
            )
        except Exception as exc:
            st.error(str(exc).replace("sk-", "sk-***"))

    result = st.session_state.get("last_report")
    if result:
        label = TEMPLATE_LABELS[result["template_used"]]
        st.markdown(
            f"""
            <section class="result-card">
                <div class="result-label">{label}</div>
                <div>{result['content']}</div>
            </section>
            """,
            unsafe_allow_html=True,
        )
        render_export_button(label, result["content"], result["sources"], "download-report", label)
        if result["fallback_used"]:
            st.info("原文里缺少明确议题或事项，所以系统已自动回退到通用文档总结。")
        render_sources(result["sources"])


def main() -> None:
    st.set_page_config(
        page_title="文档AGENT",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()
    initialize_state()
    hydrate_model_config()
    render_sidebar()

    try:
        docs = api_get("/documents")
    except Exception:
        docs = []

    render_hero(len(docs))
    render_stats(docs)

    left, right = st.columns([0.92, 1.08], gap="large")
    with left:
        render_upload_panel(docs)
    with right:
        qa_tab, report_tab = st.tabs(["问答模式", "生成模式"])
        with qa_tab:
            render_qa_panel()
        with report_tab:
            render_report_panel()


if __name__ == "__main__":
    main()
