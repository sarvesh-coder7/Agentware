"""
Code Review Agent for Agentware AI Engine.
Conducts line-by-line quality inspection, anti-pattern detection, and refactoring guidance.
"""
from app.agents.base_agent import BaseAgent


class CodeReviewAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Code Review Agent",
            role="Inspects code readability, maintainability, naming, and anti-patterns."
        )

    def get_system_prompt(self) -> str:
        return (
            "You are the Code Review Agent of Agentware. Conduct deep, line-by-line code reviews. "
            "Identify anti-patterns, code smells, duplication, and poor typing. Every finding must "
            "reference the exact file and line number where the issue was observed."
        )
