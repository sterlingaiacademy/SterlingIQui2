"""
Keep AI chat out of documents teachers copy, print or send to students.

The marking and feedback tools return a report or draft that the teacher copies
or downloads as a PDF. Models sometimes wrap it in a code block or add a chatty
sign-off ("Please let me know the next student's answer!"). This removes both.
"""

import re

_FENCE_RE = re.compile(r"```[a-zA-Z]*\n(.*?)\n?```", re.S)
_CHAT_RE = re.compile(
    r"^\W*(please\b|let me know|feel free|would you like|do you want|shall i|"
    r"if you(?:'d| would)? like|happy to|ready for the next|send (?:me )?the next|"
    r"next step\s*:|final marks\s*:|i can also|hope this helps)",
    re.I,
)


def clean_document_reply(text: str) -> str:
    if not text:
        return text
    out = text.strip()

    # A reply that is one big code block: unwrap it.
    whole = re.fullmatch(r"```[a-zA-Z]*\n(.*?)\n?```", out, re.S)
    if whole:
        out = whole.group(1).strip()
    else:
        # A feedback draft inside a code block: show it as plain text.
        out = _FENCE_RE.sub(
            lambda m: m.group(1) if m.group(1).lstrip().upper().startswith("DRAFT") else m.group(0), out
        )

    # Drop short chatty paragraphs at the end (sign-offs, offers, "next student").
    paras = re.split(r"\n\s*\n", out)
    while len(paras) > 1:
        last = paras[-1].strip()
        if len(last) < 300 and (_CHAT_RE.match(last) or re.search(r"next student", last, re.I)):
            paras.pop()
        else:
            break
    return "\n\n".join(p.rstrip() for p in paras).strip()
