# 文档AGENT

一个面向演示与面试场景的 `Agent + RAG` 文档工作台。支持上传 `Word / Excel / PDF`，完成文档切块、检索问答、总结生成，以及结果导出为 Word。

## 项目简介

这个项目的目标不是单纯“调一下大模型 API”，而是把文档上传、检索、问答、总结、导出串成一条完整链路，做成一个可演示、可解释、可扩展的小型 AI 应用。

当前支持：

- 文档问答：基于检索结果回答问题，并展示来源片段
- 总结生成：支持通用总结、周报、会议纪要
- 结果导出：问答和生成结果可导出为 `.docx`
- 文档管理：已索引文档可删除
- 多平台接入：支持 `DeepSeek / Kimi / 千问 / OpenAI / 自定义兼容接口`

## Agent 与 RAG 如何体现

- `Agent`：不是复杂多智能体，而是一个轻量路由器。系统会根据用户目标，在问答、周报、纪要、通用总结几种任务之间切换。
- `RAG`：文档先切块，再建立检索索引；回答或生成时先取相关片段，再交给模型组织结果，而不是把整份文档直接塞给模型。
- `兜底策略`：如果当前平台没有可用向量模型，系统会自动退回关键词检索，不让上传链路直接失败。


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
tests/
```

## 快速开始

```bash
pip install -r requirements.txt
uvicorn app.api:app --reload
streamlit run app/streamlit_app.py
```

默认后端地址：

```text
http://127.0.0.1:8000
```

前端页面地址：

```text
http://127.0.0.1:8501
```

## API 概览

- `POST /ingest`
- `POST /chat`
- `POST /generate-report`
- `GET /documents`
- `DELETE /documents/{document_id}`
- `GET /health`

所有推理相关请求都显式传入 `model_config`，不依赖全局环境变量。

## 真实输入输出 / 接口调用日志

下面两条是本地真实跑过的接口结果，可直接作为 README 里的运行证据。

### 1. 检查

请求：

```bash
GET /health
```

真实输出：

```json
200
{"status":"ok","templates":["general_summary","weekly_report","meeting_minutes"]}
```

说明：

- 后端服务正常启动
- 当前支持 3 种生成模板

### 2. 文档列表查询

请求：

```bash
GET /documents
```

真实输出：

```json
200
[{"document_id":"df45877beca442cfbe01174306841271","file_name":"王博宇-个人简历.pdf","file_type":".pdf","chunk_count":1}]
```

说明：

- 文档已经被成功索引并持久化
- `chunk_count=1` 表示该 PDF 当前被切成 1 个可检索片段

### 3. 一次真实上传返回日志

请求场景：

- 平台：`DeepSeek`
- 文件：`resume_source.pdf`

真实输出：

```json
200
{"documents":[{"document_id":"40a53da5d1d64924ac24e92314cfd8a9","file_name":"resume_source.pdf","file_type":".pdf","chunk_count":1}],"chunks_indexed":1}
```

说明：

- 文档上传、保存、切块、索引链路已经完整跑通

## AI 协作记录

这个项目的实现过程中，和 AI 的协作主要集中在以下几类任务：

1. 需求收敛  
把最初的“做一个 Agent / RAG 作品”收敛成一个明确场景：`文档上传 -> 问答 -> 总结 -> 导出`。

2. 技术方案拆分  
把整体系统拆成：
- 文档解析层
- 检索层
- Agent 路由层
- API 层
- Streamlit 前端层

3. 异常场景兜底  
补上“无向量模型时的关键词检索兜底”，避免某些平台没有 embedding 时整条链路失效。

4. 产品化补强  
逐步加入：
- 平台预设与 API Key 简化输入
- 文档删除
- Word 导出
- 深色主题前端

可以把这个项目理解为一种“人来定目标与取舍，AI 协助完成实现、调试与重构”的协作式开发过程。

## 真实排错记录

### 问题：上传文档返回 400，前端提示 Bad Request

真实现象：

- 前端点击“开始索引文档”后报 `400 Bad Request`
- 文档没有进入已索引列表

定位结果：

- 当时后端实际跑的是旧版本逻辑
- 旧逻辑在索引阶段会强制调用 `embedding` 接口
- 当 API Key 无效，或者平台没有可用向量模型时，上传会直接失败

当时抓到的真实错误：

```json
400
{"detail":"Embedding request failed: Error code: 401 - {'error': {'message': 'Authentication Fails, Your api key: test is invalid', 'type': 'authentication_error', 'param': None, 'code': 'invalid_request_error'}}"}
```

修复方式：

- 重启后端到最新代码版本
- 在检索层增加兜底逻辑：
  - 有 `embedding_model` 时走向量检索
  - 没有时退回关键词检索

修复后验证：

- `/health -> 200`
- `/ingest -> 200`
- 文档成功进入 `/documents`


## 演示建议

1. 在前端填入自己的模型配置
2. 上传 2 到 3 份文档
3. 问一个跨文档问题，展示来源定位
4. 选择“会议纪要”模板但上传普通材料，展示它会自动回退到通用总结
5. 再选择“通用文档总结”，展示兜底模式输出
