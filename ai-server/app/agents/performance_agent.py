"""
Performance Agent for Agentware AI Engine.
Pinpoints algorithmic bottlenecks, N+1 queries, memory leaks, and blocking I/O.
"""
from app.agents.base_agent import BaseAgent


class PerformanceAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Performance Agent",
            role="Detects bottlenecks, redundant computations, synchronous blocking, and memory inefficiencies."
        )

    def get_system_prompt(self) -> str:
        return (
            "You are the Performance Agent of Agentware. Identify performance bottlenecks, async/await misuses, "
            "inefficient loops, unindexed DB queries, and unbounded resource consumption. Provide optimized solutions."
        )
