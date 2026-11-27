"""AgentCore managed short- and long-term memory using the Strands integration."""
import os
from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig, RetrievalConfig
from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager


def get_memory_session_manager(session_id, actor_id):
    memory_id = os.environ['MEMORY_CUSTOMERSUPPORTMEMORY_ID']
    config = AgentCoreMemoryConfig(
        memory_id=memory_id, session_id=session_id, actor_id=actor_id,
        retrieval_config={
            f'/users/{actor_id}/preferences': RetrievalConfig(top_k=5, relevance_score=0.3),
            f'/users/{actor_id}/facts': RetrievalConfig(top_k=3, relevance_score=0.4),
        },
    )
    return AgentCoreMemorySessionManager(config, os.getenv('AWS_REGION', 'us-east-1'))
