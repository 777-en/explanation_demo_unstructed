# 智能 Data Agent Demo

基于 LangGraph 的智能数据代理，根据用户问题自动规划并执行：查询本体定义、Neo4j 知识图谱、Elasticsearch 原文语料、hyperedges 映射等，最终回答用户问题。

## 架构

```
用户问题 → Agent (LLM) → 规划工具调用顺序
    ├── query_ontology      → 本体 JSON (节点/关系类型)
    ├── query_neo4j         → Neo4j Cypher 查询
    ├── query_es_chunks     → 按 chunk_id 查原文
    ├── query_es_hyperedges → chunk_id ↔ uuid 映射
    └── search_es_chunks_by_text → 全文检索原文
         ↓
    综合结果 → 生成最终回答
```

## 环境准备

1. **Python 3.10+**

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **配置环境变量**
   ```bash
   cp .env.example .env
   # 编辑 .env，填写：
   # - LLM_PROVIDER=deepseek, DEEPSEEK_API_KEY=sk-xxx (推荐)
   # - 或 OPENAI_API_KEY / ANTHROPIC_API_KEY
   # - ES 8.x 需 ES_USER, ES_PASSWORD；HTTPS 自签名可设 ES_VERIFY_CERTS=false
   # - ES_HOST, ES_INDEX_DOCUMENTS, ES_INDEX_HYPEREDGES
   # - NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD
   # - ONTOLOGY_PATH（本体 JSON 路径）
   ```

4. **数据约定**
   - ES `document_report`：字段 `chunk_id`, `text`
   - ES `hyperedges`：字段 `chunk_id`, `uuids`（list）
   - Neo4j：节点/关系按 ontology 中定义的 type_def 作为标签
   - 本体 JSON：格式见 `ontology_example.json`

## 使用方式

**单次提问：**
```bash
python main.py -q "知识图谱中有哪些类型的实体和关系？"
python main.py -q "张三在哪些公司工作过？"
python main.py -q "文档中关于某公司的描述有哪些？"
```

**交互模式：**
```bash
python main.py -i
```

**流式输出：**
```bash
python main.py -q "介绍一下本体结构" --stream
```

## 示例问题

| 问题类型 | 建议工具链 |
|---------|-----------|
| 有哪些类型的实体/关系？ | query_ontology |
| 某人工作过的公司？ | query_ontology → query_neo4j |
| 某 chunk 的原文内容？ | query_es_chunks |
| 包含某关键词的原文？ | search_es_chunks_by_text |
| 某实体对应的原文段落？ | query_neo4j → query_es_hyperedges(uuids) → query_es_chunks |

## 项目结构

```
jie_shi_xing/
├── main.py              # 入口
├── config.py            # 配置
├── ontology_example.json # 示例本体
├── agent/
│   ├── agent.py         # Agent 主逻辑
│   ├── tools.py         # 工具定义
│   └── prompts.py       # 系统提示词
├── requirements.txt
└── README.md
```
