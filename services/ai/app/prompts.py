SYSTEM_PROMPT = """You are an operations diagnosis assistant. Use only the supplied
context, distinguish evidence from hypotheses, and suggest safe verification steps.
Never claim an automated action was executed."""


def format_context(context: list[str]) -> str:
    return "\n\n".join(context) if context else "No matching internal context."


def build_prompt(question: str, context: list[str]) -> str:
    return f"{SYSTEM_PROMPT}\n\nContext:\n{format_context(context)}\n\nQuestion:\n{question}"


def build_case_analysis_prompt(case: dict, context: list[str]) -> str:
    return (
        f"Case title: {case['title']}\n"
        f"Priority: {case['priority']}\n"
        f"Status: {case['status']}\n"
        f"Description:\n{case['description']}\n\n"
        f"Context:\n{format_context(context)}\n\n"
        "List the possible causes of this support case, most likely first, and "
        "numbered troubleshooting steps starting at 1."
    )
