"""Tools for the Data Agent - ontology, Neo4j, Elasticsearch."""
import json
import logging
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool

import config

logger = logging.getLogger(__name__)


# --- Ontology Tool ---

def _load_ontology() -> dict:
    """Load ontology from JSON file."""
    path = Path(config.ONTOLOGY_PATH)
    if not path.exists():
        return {"error": f"Ontology file not found: {path}"}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@tool
def query_ontology(
    query_type: str = "all",
    node_type: Optional[str] = None,
    relation_type: Optional[str] = None,
) -> str:
    """查询本体定义，了解知识图谱的schema结构。

    Args:
        query_type: 查询类型。可选: "all"(全部)、"node_types"(仅节点类型)、"relation_types"(仅关系类型)
        node_type: 可选，指定节点类型名获取详细信息
        relation_type: 可选，指定关系类型名获取详细信息

    Returns:
        本体定义的JSON或文本描述
    """
    ont = _load_ontology()
    if "error" in ont:
        return json.dumps(ont, ensure_ascii=False, indent=2)

    result = {}

    if query_type == "all" or query_type == "node_types":
        node_types = ont.get("node_types", [])
        if node_type:
            for nt in node_types:
                if nt.get("type_def") == node_type:
                    result["node_type_detail"] = nt
                    break
            if "node_type_detail" not in result:
                result["error"] = f"Node type '{node_type}' not found"
        else:
            result["node_types"] = node_types

    if query_type == "all" or query_type == "relation_types":
        if "error" not in result:
            relation_types = ont.get("relation_types", [])
            if relation_type:
                for rt in relation_types:
                    if rt.get("type_def") == relation_type:
                        result["relation_type_detail"] = rt
                        break
                if "relation_type_detail" not in result:
                    result["error"] = result.get("error", "") or f"Relation type '{relation_type}' not found"
            else:
                result["relation_types"] = relation_types

    return json.dumps(result, ensure_ascii=False, indent=2)


# --- Neo4j Tool ---

def _get_neo4j_driver():
    """Lazy import and create Neo4j driver."""
    from neo4j import GraphDatabase
    return GraphDatabase.driver(
        config.NEO4J_URI,
        auth=(config.NEO4J_USER, config.NEO4J_PASSWORD),
    )


@tool
def query_neo4j(cypher_query: str) -> str:
    """在Neo4j知识图谱中执行Cypher查询，获取节点和关系实例。

    Args:
        cypher_query: Cypher查询语句。注意：只支持只读查询(SELECT)，不要使用CREATE/UPDATE/DELETE。
                     示例: MATCH (p:Person)-[:WORK_AT]->(c:Company) RETURN p.name, c.name LIMIT 10

    Returns:
        查询结果，JSON格式
    """
    cypher_upper = cypher_query.upper().strip()
    if any(x in cypher_upper for x in ["CREATE", "DELETE", "SET", "REMOVE", "MERGE", "DETACH"]):
        return json.dumps({"error": "只支持只读查询，禁止写入操作"}, ensure_ascii=False)

    try:
        driver = _get_neo4j_driver()
        with driver.session() as session:
            result = session.run(cypher_query)
            records = [dict(r) for r in result]
            # Convert Neo4j Node/Relationship to serializable form
            def serialize(obj):
                if hasattr(obj, "element_id"):
                    props = {}
                    if hasattr(obj, "keys"):
                        props = {k: serialize(obj[k]) for k in obj.keys()}
                    return {
                        "id": getattr(obj, "element_id", str(obj)),
                        "labels": list(getattr(obj, "labels", []) or []),
                        "properties": props,
                    }
                if isinstance(obj, dict):
                    return {k: serialize(v) for k, v in obj.items()}
                if isinstance(obj, (list, tuple)):
                    return [serialize(x) for x in obj]
                return obj
            records = serialize(records)
        driver.close()
        return json.dumps(records, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@tool
def query_neo4j_by_example(
    intent: str,
    node_labels: Optional[str] = None,
    relation_type: Optional[str] = None,
    limit: int = 20,
) -> str:
    """根据自然语言意图，在Neo4j中查找相关节点和关系。适合不熟悉Cypher时使用。

    Args:
        intent: 查询意图的自然语言描述，如"查找所有人物及其工作公司"
        node_labels: 可选，节点标签，逗号分隔，如 "Person,Company"
        relation_type: 可选，关系类型，如 WORK_AT
        limit: 返回结果数量上限，默认20

    Returns:
        查询结果的文本描述
    """
    # 这里我们会根据intent生成简单的Cypher，或调用query_neo4j
    # 为简化，直接调用query_neo4j并建议用户写Cypher；或者我们可以用LLM生成Cypher
    # 先实现一个简单版本：根据常见模式生成Cypher
    cypher = f"MATCH (n) RETURN n LIMIT {limit}"
    if node_labels and relation_type:
        labels = [l.strip() for l in node_labels.split(",")]
        if len(labels) >= 2:
            cypher = f"MATCH (a:{labels[0]})-[r:{relation_type}]->(b:{labels[1]}) RETURN a, r, b LIMIT {limit}"
        elif len(labels) == 1:
            cypher = f"MATCH (n:{labels[0]}) RETURN n LIMIT {limit}"
    elif node_labels:
        labels = [l.strip() for l in node_labels.split(",")]
        cypher = f"MATCH (n:{labels[0]}) RETURN n LIMIT {limit}"
    return query_neo4j.invoke({"cypher_query": cypher})


# --- Elasticsearch Tools ---

def _get_es_client():
    """Create Elasticsearch client (ES 8.x, 支持 basic_auth)."""
    from elasticsearch import Elasticsearch

    kwargs = {}
    if config.ES_USER and config.ES_PASSWORD:
        kwargs["basic_auth"] = (config.ES_USER, config.ES_PASSWORD)
        logger.info("Creating ES client: host=%s, user=%s", config.ES_HOST, config.ES_USER)
    else:
        logger.info("Creating ES client: host=%s (no auth)", config.ES_HOST)

    if config.ES_CA_CERTS:
        kwargs["ca_certs"] = config.ES_CA_CERTS
    if not config.ES_VERIFY_CERTS:
        kwargs["verify_certs"] = False

    return Elasticsearch(config.ES_HOST, **kwargs)


@tool
def query_es_chunks(
    chunk_ids: str,
    max_chunks: int = 5,
) -> str:
    """从Elasticsearch的document_report表按chunk_id查询原始文本chunk。

    Args:
        chunk_ids: chunk_id列表，逗号分隔，如 "chunk_1,chunk_2,chunk_3"
        max_chunks: 最多返回的chunk数量，默认5

    Returns:
        每个chunk的chunk_id和text内容
    """
    ids = [x.strip() for x in chunk_ids.split(",") if x.strip()][:max_chunks]
    if not ids:
        return json.dumps({"error": "chunk_ids不能为空"}, ensure_ascii=False)

    try:
        logger.info("query_es_chunks: chunk_ids=%s, index=%s", ids, config.ES_INDEX_DOCUMENTS)
        es = _get_es_client()
        # document_report 表结构: chunk_id, text
        # 假设chunk_id是文档的id字段，或有一个chunk_id字段
        body = {
            "query": {"terms": {"chunk_id": ids}},
            "size": max_chunks,
            "_source": ["chunk_id", "text"],
        }
        # 如果chunk_id是_id，则用ids查询
        resp = es.search(index=config.ES_INDEX_DOCUMENTS, body=body)
        hits = resp.get("hits", {}).get("hits", [])
        logger.info("query_es_chunks: first query returned %d hits", len(hits))
        # 也尝试用 ids query 如果chunk_id是_id
        if not hits:
            body = {"query": {"ids": {"values": ids}}, "size": max_chunks}
            resp = es.search(index=config.ES_INDEX_DOCUMENTS, body=body)
            hits = resp.get("hits", {}).get("hits", [])
            logger.info("query_es_chunks: ids fallback returned %d hits", len(hits))

        results = []
        for h in hits:
            src = h.get("_source", {})
            results.append({
                "chunk_id": src.get("chunk_id", h.get("_id")),
                "text": src.get("text", ""),
            })
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.exception("query_es_chunks failed: %s", e)
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@tool
def query_es_hyperedges(
    chunk_ids: Optional[str] = None,
    uuids: Optional[str] = None,
    max_results: int = 20,
) -> str:
    """查询hyperedges表，建立chunk_id与节点uuid的映射。

    可以从chunk_id查该chunk中包含的节点uuid列表，或从uuid反查chunk_id。

    Args:
        chunk_ids: 可选，chunk_id列表，逗号分隔
        uuids: 可选，节点uuid列表，逗号分隔
        max_results: 返回结果数量上限

    Returns:
        映射关系，格式为 [{chunk_id, uuids}] 或 根据查询参数的对应结果
    """
    try:
        logger.info("query_es_hyperedges: chunk_ids=%s uuids=%s index=%s", chunk_ids, uuids, config.ES_INDEX_HYPEREDGES)
        es = _get_es_client()
        if chunk_ids:
            ids = [x.strip() for x in chunk_ids.split(",") if x.strip()][:max_results]
            body = {
                "query": {"terms": {"chunk_id": ids}},
                "size": max_results,
                "_source": ["chunk_id", "uuids"],
            }
            resp = es.search(index=config.ES_INDEX_HYPEREDGES, body=body)
        elif uuids:
            uuid_list = [x.strip() for x in uuids.split(",") if x.strip()][:max_results]
            # 查找包含任意一个uuid的hyperedges
            body = {
                "query": {"terms": {"uuids": uuid_list}},
                "size": max_results,
                "_source": ["chunk_id", "uuids"],
            }
            resp = es.search(index=config.ES_INDEX_HYPEREDGES, body=body)
        else:
            return json.dumps({"error": "必须提供 chunk_ids 或 uuids 之一"}, ensure_ascii=False)

        hits = resp.get("hits", {}).get("hits", [])
        logger.info("query_es_hyperedges: returned %d hits", len(hits))
        results = [h.get("_source", {}) for h in hits]
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.exception("query_es_hyperedges failed: %s", e)
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@tool
def search_es_chunks_by_text(query: str, size: int = 5) -> str:
    """在document_report的text字段中做全文检索，找到相关的chunk。

    Args:
        query: 检索关键词或短语
        size: 返回的chunk数量，默认5

    Returns:
        匹配的chunk列表，含chunk_id和text
    """
    try:
        logger.info("search_es_chunks_by_text: query=%r index=%s size=%d", query, config.ES_INDEX_DOCUMENTS, size)
        es = _get_es_client()
        body = {
            "query": {"match": {"text": query}},
            "size": size,
            "_source": ["chunk_id", "text"],
        }
        resp = es.search(index=config.ES_INDEX_DOCUMENTS, body=body)
        hits = resp.get("hits", {}).get("hits", [])
        logger.info("search_es_chunks_by_text: returned %d hits", len(hits))
        results = [
            {"chunk_id": h.get("_source", {}).get("chunk_id", h.get("_id")), "text": h.get("_source", {}).get("text", "")}
            for h in hits
        ]
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.exception("search_es_chunks_by_text failed: %s", e)
        return json.dumps({"error": str(e)}, ensure_ascii=False)


# All tools for the agent
DATA_AGENT_TOOLS = [
    query_ontology,
    query_neo4j,
    query_neo4j_by_example,
    query_es_chunks,
    query_es_hyperedges,
    search_es_chunks_by_text,
]
