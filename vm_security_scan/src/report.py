import html


def table(headers: list[str], rows: list[list[object]]) -> str:
    def cells(tag: str, values: list) -> str:
        return "".join(f"<{tag}>{html.escape(str(value))}</{tag}>" for value in values)

    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    style = (
        "<style>table{border-collapse:collapse}th,td{border:1px solid #d1d9e0;padding:4px 8px;"
        "text-align:left;vertical-align:top;white-space:pre-wrap}</style>"
    )
    return f"{style}<table><tr>{cells('th', headers)}</tr>{body}</table>"
