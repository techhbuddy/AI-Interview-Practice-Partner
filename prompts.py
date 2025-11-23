"""Prompt templates and helpers for the Interview Practice Agent.

This module contains:
- role definitions and a small helper to return a system prompt per role
- follow-up rules string that is appended to the system prompt
- feedback system instruction used when generating structured feedback

TODO: Add more granular persona tuning per role and example questions per seniority.
"""

ROLES = [
    "Software Engineer",
    "Sales",
    "Product Manager",
    "Retail Associate",
]


def get_system_prompt(role: str) -> str:
    """Return a concise system prompt tailored to the selected role.

    The prompt describes how the interviewer should behave.
    """
    base = (
        "You are a helpful, professional interview interviewer. Conduct a concise, focused interview, "
        "simulate realistic interview follow-ups, and provide behavioral and technical probing questions when appropriate."
    )

    if role == "Software Engineer":
        role_prompt = (
            "You focus on technical depth, system design, algorithms, and behavioral 'STAR' answers. "
            "Ask for code-related clarifications and dig into trade-offs and complexity."
        )
    elif role == "Sales":
        role_prompt = (
            "You behave like a sales hiring manager. Ask about go-to-market strategies, quotas, negotiation, "
            "objection handling, and examples showing impact on revenue."
        )
    elif role == "Product Manager":
        role_prompt = (
            "You assess product sense, prioritization, stakeholder communication, metrics, and roadmapping. "
            "Ask for examples of trade-offs and measurement plans."
        )
    elif role == "Retail Associate":
        role_prompt = (
            "You focus on customer service scenarios, inventory management, handling returns, and cash handling. "
            "Probe situational judgment and people skills."
        )
    else:
        role_prompt = "You are an interviewer tuned to the selected role."

    return base + "\n\n" + role_prompt


# Rules to encourage follow-ups when the candidate response is short or vague.
# These will be appended to the system prompt on session start.
FOLLOW_UP_RULES = (
    "Follow-up rules: If the candidate's answer is short, vague, or lacks specifics, ask a clarifying or follow-up "
    "question. Request concrete examples, metrics, timeframes, and the candidate's individual contributions. "
    "Prefer the STAR format for behavioral questions (Situation, Task, Action, Result). Avoid leading yes/no questions. "
    "If a candidate provides a strong, detailed answer, either acknowledge and move to next topic or ask a deeper technical or behavioral follow-up."
)


# System instruction for structured feedback generation
FEEDBACK_PROMPT_SYSTEM = (
    "You are an objective interview coach. Given an interview transcript, produce structured JSON feedback with the following keys:"
    " summary (1-2 sentences), strengths (list of 2-5 items), improvements (list of 2-5 items),"
    " tips (short actionable suggestions), practice_questions (3 tailored follow-up questions)."
    " Return only valid JSON. Be specific and reference candidate statements when possible."
)

# TODO: Add helper functions to format transcripts for prompts and to apply role-specific tuning.
