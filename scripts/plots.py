"""Small accessible SVG bar charts for the repository's dataset report."""

from html import escape


def bars(title: str, subtitle: str, values: dict[str, int], maximum: int, color: str) -> str:
    height = 132 + len(values) * 42
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 {height}" '
        'role="img" aria-labelledby="heading note">',
        f'<title id="heading">{escape(title)}</title><desc id="note">{escape(subtitle)}</desc>',
        '<rect width="100%" height="100%" fill="#fcfaf6" rx="20"/>',
        '<g font-family="Arial, sans-serif" fill="#1e332c">',
        f'<text x="30" y="42" font-size="25" font-weight="bold">{escape(title)}</text>',
        f'<text x="30" y="69" font-size="15" fill="#52645d">{escape(subtitle)}</text>',
    ]
    for index, (label, value) in enumerate(values.items()):
        y = 108 + index * 42
        width = 460 * value / maximum
        parts.extend([
            f'<text x="30" y="{y+6}" font-size="17">{escape(label)}</text>',
            f'<rect x="166" y="{y-8}" width="460" height="16" rx="4" fill="#e8eae3"/>',
            f'<rect x="166" y="{y-8}" width="{width:.2f}" height="16" rx="4" fill="{color}"/>',
            f'<text x="708" y="{y+6}" font-size="17" font-weight="bold" text-anchor="end">{value:,}</text>',
        ])
    parts.extend(["</g>", "</svg>"])
    return "\n".join(parts) + "\n"
