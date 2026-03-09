"""Configuration for Data Agent."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# LLM
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

# Elasticsearch
ES_HOST = os.getenv("ES_HOST", "http://localhost:9200")
ES_INDEX_DOCUMENTS = os.getenv("ES_INDEX_DOCUMENTS", "document_report")
ES_INDEX_HYPEREDGES = os.getenv("ES_INDEX_HYPEREDGES", "hyperedges")

# Neo4j
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

# Ontology
ONTOLOGY_PATH = os.getenv("ONTOLOGY_PATH", str(Path(__file__).parent / "ontology_example.json"))
