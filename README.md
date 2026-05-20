# 多模型可配置的文档智能总结助手

这是一个面向作品集和面试展示的 `Agent + RAG` Demo。它支持上传 `Word / Excel / PDF`，并提供：

- 文档问答：先检索，再回答，并附来源片段
- 通用文档总结：当材料没有明确议题或事项时自动兜底
- 周报 / 会议纪要：当材料中存在较明显结构化信号时使用对应模板
- 用户自填模型配置：支持前端输入 `Base URL / API Key / Chat Model / Embedding Model`

## Agent 和 RAG 怎么体现

- `Agent`：不是复杂多代理，而是轻量任务路由器。它会判断当前请求更像问答、周报、纪要还是通用总结，再调用对应工具链。
- `RAG`：不是把整份文档直接扔给模型，而是先把文档切块、建立向量索引、检索最相关片段，再基于片段回答或生成。

## 无议题时怎么处理

如果原始材料没有明显的 `议题 / 事项 / 行动项 / 负责人` 这类结构化信号，系统不会强行编造纪要结构，而是自动回退到 `通用文档总结`，输出：

1. 核心内容
2. 关键数据或事实
3. 风险或问题
4. 后续建议

## 项目结构

```text
app/
  api.py
  models.py
  streamlit_app.py
  services/
    document_parser.py
    model_client.py
    orchestrator.py
    retriever.py
    storage.py
    workflow.py
data/
tests/
```

## 快速开始

```bash
pip install -r requirements.txt
uvicorn app.api:app --reload
streamlit run app/streamlit_app.py
```

默认后端地址是 `http://127.0.0.1:8000`。

## API

- `POST /ingest`
- `POST /chat`
- `POST /generate-report`
- `GET /documents`

所有推理相关接口都显式接收 `model_config`，不依赖全局环境变量。

## 演示建议

1. 在前端填入自己的模型配置
2. 上传 2 到 3 份文档
3. 问一个跨文档问题，展示来源定位
4. 选择“会议纪要”模板但上传普通材料，展示它会自动回退到通用总结
5. 再选择“通用文档总结”，展示兜底模式输出
