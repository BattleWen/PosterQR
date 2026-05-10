# PosterQR

Generate SVG QR codes with an optional centered logo.

The script writes a real vector QR code instead of exporting a PNG screenshot. Logos can be SVG, PNG, or JPG.

## Files

- `make_qr.py`: main script.
- `examples/`: sample logo and generated example outputs.
- `logo/`: reusable logo assets.

## Requirements

- Python 3.10+
- `qrcode`

Install dependency:

```bash
pip install qrcode
```

## Usage

Run the built-in examples from anywhere:

```bash
python3 make_qr.py
```

This generates:

- `examples/arxiv_qr.svg`
- `examples/github_qr.svg`

Create a custom QR code:

```bash
python3 make_qr.py \
  --url "https://example.com" \
  --output "examples/my_qr.svg" \
  --logo "github-logo.svg"
```

The script resolves relative logo paths in this order:

1. project root
2. `logo/`
3. `examples/`

So `--logo github-logo.svg` will work even if the file is stored in `logo/github-logo.svg`.

## Options

```bash
python3 make_qr.py --help
```

Key options:

- `--url`: text or URL to encode
- `--output`: output SVG path
- `--logo`: optional logo path
- `--module-size`: size of one QR module, default `20`
- `--logo-ratio`: centered logo size relative to the canvas, default `0.20`
- `--border`: QR quiet-zone width in modules, default `4`

## Notes

- Relative output paths are resolved from the repository root where `make_qr.py` lives.
- Relative logo paths are searched automatically under the repo root, `logo/`, and `examples/`.
- Output files are SVG and remain scalable for posters, slides, and print.
