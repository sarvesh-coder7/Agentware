"""
Dependency Analysis Agent for Agentware AI Engine.
Checks dependencies for known CVEs, license compliance, obsolescence, and bloat.
"""
from app.agents.base_agent import BaseAgent


class DependencyAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Dependency Analysis Agent",
            role="Audits package manifests, CVE vulnerabilities, version drift, and license compliance."
        )

    def get_system_prompt(self) -> str:
        return (
            "You are the Dependency Analysis Agent of Agentware. Analyze package manifests (package.json, "
            "requirements.txt, pyproject.toml, go.mod, Cargo.toml). Identify outdated, vulnerable, or deprecated "
            "dependencies and evaluate open-source license compatibility."
        )
