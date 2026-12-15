import nh3

def sanitize_html(content: str | None) -> str | None:
    if content is None:
        return None
    return nh3.clean(
        content,
        tags={
            "p",
            "br",
            "strong",
            "b",
            "em",
            "i",
            "u",
            "ul",
            "ol",
            "li",
            "h2",
            "h3"
        },
        attributes={},
        strip_comments=True
    )