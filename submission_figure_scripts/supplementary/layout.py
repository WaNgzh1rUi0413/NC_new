"""SI page layout functions retained from the manuscript assembly scripts (see README)."""

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def fit_panel(path: Path, size: tuple[int, int]) -> Image.Image:
    image = Image.open(path).convert("RGB")
    image.thumbnail(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, "white")
    canvas.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
    return canvas


def combine(paths: list[Path], output: Path, rows: int, cols: int, labels: list[str]) -> None:
    panel_size = (1500, 1150)
    canvas = Image.new("RGB", (panel_size[0] * cols, panel_size[1] * rows), "white")
    draw = ImageDraw.Draw(canvas)
    for index, (path, label) in enumerate(zip(paths, labels)):
        panel = fit_panel(path, panel_size)
        x = (index % cols) * panel_size[0]
        y = (index // cols) * panel_size[1]
        canvas.paste(panel, (x, y))
        draw.text((x + 18, y + 12), label, fill="black", stroke_width=1, stroke_fill="white")
    canvas.save(output, dpi=(300, 300))


def combine_tight(paths: list[Path], output: Path, direction: str, labels: list[str], gap: int = 20) -> None:
    images = [Image.open(path).convert("RGB") for path in paths]
    label_band = 54
    resized = []
    if direction == "horizontal":
        target_height = 1200
        for image in images:
            width = round(image.width * target_height / image.height)
            resized.append(image.resize((width, target_height), Image.Resampling.LANCZOS))
        canvas = Image.new("RGB", (sum(im.width for im in resized) + gap * (len(resized) - 1), target_height + label_band), "white")
        cursor = 0
        for label, image in zip(labels, resized):
            canvas.paste(image, (cursor, label_band))
            ImageDraw.Draw(canvas).text((cursor + 12, 10), label, fill="black")
            cursor += image.width + gap
    else:
        target_width = 2800
        for image in images:
            height = round(image.height * target_width / image.width)
            resized.append(image.resize((target_width, height), Image.Resampling.LANCZOS))
        canvas = Image.new("RGB", (target_width, sum(im.height + label_band for im in resized) + gap * (len(resized) - 1)), "white")
        cursor = 0
        draw = ImageDraw.Draw(canvas)
        for label, image in zip(labels, resized):
            draw.text((12, cursor + 10), label, fill="black")
            canvas.paste(image, (0, cursor + label_band))
            cursor += label_band + image.height + gap
    canvas.save(output, dpi=(300, 300))


def panel_font():
    for path in (Path(r"C:\Windows\Fonts\arialbd.ttf"), Path(r"C:\Windows\Fonts\arial.ttf")):
        if path.exists():
            return ImageFont.truetype(str(path), 30)
    return ImageFont.load_default()


def compose_flow_page(top_path: Path, bottom_path: Path, size: tuple[int, int]) -> bytes:
    width, height = size
    label_band = 72
    gap = 22
    font = panel_font()
    items = []
    for label, heading, path in (
        ("e", "Volume-to-capacity ratio", top_path),
        ("f", "V/C redistribution", bottom_path),
    ):
        image = Image.open(path).convert("RGB")
        scaled_height = round(image.height * width / image.width)
        image = image.resize((width, scaled_height), Image.Resampling.LANCZOS)
        items.append((label, heading, image))

    natural_height = sum(label_band + image.height for _, _, image in items) + gap
    canvas = Image.new("RGB", (width, natural_height), "white")
    draw = ImageDraw.Draw(canvas)
    cursor = 0
    for index, (label, heading, image) in enumerate(items):
        draw.text((14, cursor + 15), label, fill="#202525", font=font)
        draw.text((72, cursor + 15), heading, fill="#202525", font=font)
        canvas.paste(image, (0, cursor + label_band))
        cursor += label_band + image.height
        if index == 0:
            cursor += gap
            draw.line((70, cursor - gap // 2, width - 80, cursor - gap // 2), fill="#D8DDDC", width=2)

    if canvas.size != size:
        canvas = canvas.resize(size, Image.Resampling.LANCZOS)
    stream = BytesIO()
    canvas.save(stream, format="PNG", dpi=(300, 300), optimize=True)
    return stream.getvalue()
