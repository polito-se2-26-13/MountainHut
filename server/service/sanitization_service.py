import nh3

def sanitize_html(content: str) -> str:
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