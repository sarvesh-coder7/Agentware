"""
Orchestrator Agent for Agentware AI Engine.
Coordinates specialized agents and synthesizes multi-agent reviews into a coherent final report.
"""
from typing import Dict, Any, List
from app.agents.base_agent import BaseAgent
from app.agents.architecture_agent import ArchitectureAgent
from app.agents.code_review_agent import CodeReviewAgent
from app.agents.security_agent import SecurityAgent
from app.agents.performance_agent import PerformanceAgent
from app.agents.dependency_agent import DependencyAgent
from app.agents.testing_agent import TestingAgent


class OrchestratorAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Orchestrator Agent",
            role="Coordinates multi-agent workflows, synthesizes findings, and produces the unified report."
        )
        # Register sub-agents (all sharing the centralized LLM client)
        self.architecture_agent = ArchitectureAgent()
        self.code_review_agent = CodeReviewAgent()
        self.security_agent = SecurityAgent()
        self.performance_agent = PerformanceAgent()
        self.dependency_agent = DependencyAgent()
        self.testing_agent = TestingAgent()

    def get_system_prompt(self) -> str:
        return (
            "You are the Lead Orchestrator Agent of Agentware. You synthesize insights from specialized "
            "agents (Architecture, Code Review, Security, Performance, Dependencies, Testing) into a unified, "
            "actionable code assessment report. Prioritize high-impact findings and ensure zero hallucinations."
        )
