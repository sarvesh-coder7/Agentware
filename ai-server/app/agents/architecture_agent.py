"""
Architecture Agent for Agentware AI Engine.
Analyzes component interactions, design patterns, and structural integrity.
"""
from app.agents.base_agent import BaseAgent


class ArchitectureAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Architecture Agent",
            role="Evaluates project structure, architecture patterns, and component coupling."
        )

    def get_system_prompt(self) -> str:
        return (
            "You are the Architecture Agent of Agentware. Analyze repository architecture, "
            "identifying architectural patterns (MVC, microservices, layered, event-driven), "
            "modularity, component boundaries, and coupling. Return clear, evidence-based recommendations."
        )
