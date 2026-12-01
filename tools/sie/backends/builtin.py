from __future__ import annotations
import os


def generate(sandbox_root: str, reflections: list[dict]) -> list[dict]:
    """Default deterministic proposer: turn each reflection's supplied fix_content into a proposal.

    It discovers no fixes itself; --live or --proposer llm-artifact select model proposers."""
    props = []
    for ref in reflections:
        fr = ref.get("file_rel")
        fc = ref.get("fix_content")
        if fr and fc:
            props.append({"file_rel": fr, "new_content": fc,
                          "fixes": ref.get("target_failure", "")})
    return props
