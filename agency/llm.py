from .config import get


def ask(system: str, user: str, max_tokens: int = 1500):
    """Returns text from Claude, or None when no API key / call fails (demo mode)."""
    key = get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic
        c = anthropic.Anthropic(api_key=key)
        r = c.messages.create(model=get("CLAUDE_MODEL", "claude-sonnet-4-6"), max_tokens=max_tokens,
                              system=system, messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in r.content if b.type == "text")
    except Exception:
        return None
