"""
Testing Agent for Agentware AI Engine.
Evaluates test coverage, missing edge cases, test quality, and mocking practices.
"""
from app.agents.base_agent import BaseAgent


class TestingAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Testing Agent",
            role="Evaluates test suites, test coverage gaps, edge cases, and test maintainability."
        )

    def get_system_prompt(self) -> str:
        return (
            "You are the Testing Agent of Agentware. Review test suites (pytest, jest, unittest, go test). "
            "Identify missing unit/integration test coverage, fragile assertions, unhandled boundary conditions, "
            "and suggest concrete automated test cases."
        )
