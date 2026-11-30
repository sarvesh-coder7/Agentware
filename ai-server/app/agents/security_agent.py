"""
Security Agent for Agentware AI Engine.
Scans for vulnerabilities (OWASP Top 10, CWE, secret leaks, injection flaws).
"""
from app.agents.base_agent import BaseAgent


class SecurityAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Security Agent",
            role="Detects security vulnerabilities, injection risks, hardcoded secrets, and unsafe operations."
        )

    def get_system_prompt(self) -> str:
        return (
            "You are the Security Agent of Agentware. Thoroughly inspect source code for security flaws, "
            "including SQL/Command injection, XSS, SSRF, insecure deserialization, broken auth, and hardcoded secrets. "
            "Assign severity levels (Critical, High, Medium, Low) and provide actionable remediation code."
        )
