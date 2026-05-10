import argparse
import base64
import mimetypes
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import qrcode


DEFAULT_TARGETS = (
    {
        "url": "https://arxiv.org/pdf/2602.01539",
        "output": "examples/arxiv_qr.svg",
        "logo": "examples/arxiv-logo.svg",
    },
    {
        "url": "https://github.com/AI45Lab/MAGIC",
        "output": "examples/github_qr.svg",
        "logo": "logo/github-logo.svg",
    },
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate SVG QR codes, optionally with a centered logo.",
    )
    parser.add_argument("--url", help="The URL or text to encode.")
    parser.add_argument("--output", help="Output SVG path.")
    parser.add_argument("--logo", help="Optional logo path (.svg/.png/.jpg).")
    parser.add_argument(
        "--module-size",
        type=float,
        default=20,
        help="Size of one QR module in SVG units.",
    )
    parser.add_argument(
        "--logo-ratio",
        type=float,
        default=0.20,
        help="Logo width/height as a fraction of the QR canvas.",
    )
    parser.add_argument(
        "--border",
        type=int,
        default=4,
        help="Quiet-zone border in QR modules.",
    )
    args = parser.parse_args()

    if args.url or args.output or args.logo:
        if not args.url or not args.output:
            parser.error("--url and --output must be provided together.")

    return args


def resolve_path(path_str, base_dir):
    path = Path(path_str)
    if path.is_absolute():
        return path
    return base_dir / path


def resolve_existing_path(path_str, base_dir, search_dirs=()):
    path = Path(path_str)
    if path.is_absolute():
        return path

    candidates = [base_dir / path]
    for search_dir in search_dirs:
        candidates.append(base_dir / search_dir / path)

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return candidates[0]


def fmt(value):
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def parse_svg_length(raw_value):
    match = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", raw_value or "")
    if not match:
        raise ValueError(f"Could not parse SVG length from {raw_value!r}")
    return float(match.group())


def extract_inner_svg(raw_svg):
    open_tag = re.search(r"<svg\b[^>]*>", raw_svg, flags=re.IGNORECASE)
    close_index = raw_svg.lower().rfind("</svg>")
    if not open_tag or close_index == -1:
        raise ValueError("Invalid SVG file: missing <svg> root element.")
    return raw_svg[open_tag.end() : close_index].strip()


def load_svg_logo(logo_path):
    raw_svg = logo_path.read_text(encoding="utf-8")
    root = ET.fromstring(raw_svg)
    view_box = root.attrib.get("viewBox")

    if view_box:
        numbers = [float(item) for item in view_box.replace(",", " ").split()]
        if len(numbers) != 4:
            raise ValueError(f"Invalid viewBox in {logo_path}")
        min_x, min_y, width, height = numbers
    else:
        min_x = 0.0
        min_y = 0.0
        width = parse_svg_length(root.attrib.get("width"))
        height = parse_svg_length(root.attrib.get("height"))

    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid SVG logo size in {logo_path}")

    return {
        "min_x": min_x,
        "min_y": min_y,
        "width": width,
        "height": height,
        "markup": extract_inner_svg(raw_svg),
    }


def build_qr_path(matrix, module_size):
    commands = []

    # Merge contiguous dark modules per row to keep the SVG compact.
    for row_index, row in enumerate(matrix):
        col_index = 0
        while col_index < len(row):
            if not row[col_index]:
                col_index += 1
                continue

            start = col_index
            while col_index < len(row) and row[col_index]:
                col_index += 1

            x = start * module_size
            y = row_index * module_size
            width = (col_index - start) * module_size
            commands.append(
                f"M{fmt(x)} {fmt(y)}h{fmt(width)}v{fmt(module_size)}H{fmt(x)}Z"
            )

    return "".join(commands)


def build_logo_markup(logo_path, canvas_size, logo_ratio):
    if not logo_path:
        return ""

    logo_box = canvas_size * logo_ratio
    background_size = logo_box * 1.25
    background_x = (canvas_size - background_size) / 2
    background_y = (canvas_size - background_size) / 2
    radius = background_size * 0.18

    elements = [
        (
            f'<rect x="{fmt(background_x)}" y="{fmt(background_y)}" '
            f'width="{fmt(background_size)}" height="{fmt(background_size)}" '
            f'rx="{fmt(radius)}" ry="{fmt(radius)}" fill="white"/>'
        )
    ]

    suffix = logo_path.suffix.lower()
    if suffix == ".svg":
        logo = load_svg_logo(logo_path)
        scale = min(logo_box / logo["width"], logo_box / logo["height"])
        placed_width = logo["width"] * scale
        placed_height = logo["height"] * scale
        x = (canvas_size - placed_width) / 2
        y = (canvas_size - placed_height) / 2

        elements.append(
            f'<g transform="translate({fmt(x)} {fmt(y)})">'
            f'<g transform="scale({fmt(scale)})">'
            f'<g transform="translate({fmt(-logo["min_x"])} {fmt(-logo["min_y"])})">'
            f'{logo["markup"]}'
            f"</g></g></g>"
        )
    else:
        mime_type = mimetypes.guess_type(logo_path.name)[0] or "application/octet-stream"
        encoded = base64.b64encode(logo_path.read_bytes()).decode("ascii")
        x = (canvas_size - logo_box) / 2
        y = (canvas_size - logo_box) / 2

        elements.append(
            f'<image href="data:{mime_type};base64,{encoded}" '
            f'x="{fmt(x)}" y="{fmt(y)}" width="{fmt(logo_box)}" '
            f'height="{fmt(logo_box)}" preserveAspectRatio="xMidYMid meet"/>'
        )

    return "\n  ".join(elements)


def make_svg_qr_with_logo(
    url,
    output_svg,
    logo_path=None,
    module_size=20,
    logo_ratio=0.20,
    border=4,
):
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=1,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)

    matrix = qr.get_matrix()
    canvas_size = len(matrix) * module_size
    qr_path = build_qr_path(matrix, module_size)
    logo_markup = build_logo_markup(logo_path, canvas_size, logo_ratio)

    svg_content = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{fmt(canvas_size)}" height="{fmt(canvas_size)}" viewBox="0 0 {fmt(canvas_size)} {fmt(canvas_size)}">
  <rect width="100%" height="100%" fill="white"/>
  <path d="{qr_path}" fill="black" shape-rendering="crispEdges"/>
  {logo_markup}
</svg>
"""

    output_svg.parent.mkdir(parents=True, exist_ok=True)
    output_svg.write_text(svg_content, encoding="utf-8")


def generate_defaults(base_dir, module_size, logo_ratio, border):
    for target in DEFAULT_TARGETS:
        make_svg_qr_with_logo(
            url=target["url"],
            output_svg=resolve_path(target["output"], base_dir),
            logo_path=resolve_existing_path(
                target["logo"],
                base_dir,
                search_dirs=("logo", "examples"),
            ),
            module_size=module_size,
            logo_ratio=logo_ratio,
            border=border,
        )


def main():
    args = parse_args()
    base_dir = Path(__file__).resolve().parent

    if args.url:
        logo_path = (
            resolve_existing_path(
                args.logo,
                base_dir,
                search_dirs=("logo", "examples"),
            )
            if args.logo
            else None
        )
        make_svg_qr_with_logo(
            url=args.url,
            output_svg=resolve_path(args.output, base_dir),
            logo_path=logo_path,
            module_size=args.module_size,
            logo_ratio=args.logo_ratio,
            border=args.border,
        )
        return

    generate_defaults(
        base_dir=base_dir,
        module_size=args.module_size,
        logo_ratio=args.logo_ratio,
        border=args.border,
    )


if __name__ == "__main__":
    main()
