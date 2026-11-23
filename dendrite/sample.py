from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

Array = np.ndarray


def _new_mask(shape: tuple[int, int]) -> Image.Image:
    height, width = shape
    return Image.new("L", (width, height), 0)


def _mask_array(mask_image: Image.Image) -> np.ndarray:
    return np.asarray(mask_image) > 0


def _render_image(
    mask: np.ndarray,
    *,
    polarity: str,
    illumination: float,
    noise: float,
    salt_pepper: float,
    rng: np.random.Generator,
) -> np.ndarray:
    if polarity not in {"bright", "dark"}:
        raise ValueError("polarity must be 'bright' or 'dark'")

    image = np.where(mask, 0.86, 0.14).astype(np.float32)

    if illumination > 0:
        height, width = mask.shape
        x = np.linspace(-1.0, 1.0, width, dtype=np.float32)
        y = np.linspace(-1.0, 1.0, height, dtype=np.float32)
        image += (x[None, :] + y[:, None]) * 0.5 * illumination

    if noise > 0:
        image += rng.normal(0.0, noise, mask.shape).astype(np.float32)

    if salt_pepper > 0:
        hits = rng.random(mask.shape) < salt_pepper
        pepper = rng.random(mask.shape) < 0.5
        image[hits & pepper] = 0.0
        image[hits & ~pepper] = 1.0

    image = np.clip(image, 0.0, 1.0)
    if polarity == "dark":
        image = 1.0 - image
    return image.astype(np.float32)


def synthetic_dendrite_image(
    shape: tuple[int, int] = (256, 256),
    *,
    seed: int = 0,
    width: int = 6,
    spacing: int = 48,
    illumination: float = 0.0,
    noise: float = 0.0,
    salt_pepper: float = 0.0,
    polarity: str = "bright",
    jitter: float = 0.0,
    n_trunks: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Create a branching dendrite image with a known foreground mask."""
    rng = np.random.default_rng(seed)
    height, width_px = shape
    mask_image = _new_mask(shape)
    drawer = ImageDraw.Draw(mask_image)

    trunk_count = n_trunks or max(2, int(round(width_px / spacing)))
    trunk_positions = np.linspace(
        spacing / 2, width_px - spacing / 2, trunk_count
    ).astype(int)
    jitter_amount = int(round(jitter))

    for trunk_x in trunk_positions:
        drawer.line([(int(trunk_x), 0), (int(trunk_x), height - 1)], fill=255, width=width)

        for index, y in enumerate(range(spacing // 2, height, spacing)):
            direction = 1 if index % 2 == 0 else -1
            offset_y = (
                int(rng.integers(-jitter_amount, jitter_amount + 1))
                if jitter_amount
                else 0
            )
            offset_x = (
                int(rng.integers(-jitter_amount, jitter_amount + 1))
                if jitter_amount
                else 0
            )
            branch_y = int(np.clip(y + offset_y, 0, height - 1))
            branch_length = max(6, spacing // 2 + offset_x)
            branch_x = int(np.clip(trunk_x + direction * branch_length, 0, width_px - 1))
            drawer.line(
                [(int(trunk_x), branch_y), (branch_x, branch_y)],
                fill=255,
                width=max(2, width - 2),
            )

            if rng.random() < 0.75:
                tertiary_y = int(
                    np.clip(
                        branch_y + (spacing // 3 if rng.random() < 0.5 else -spacing // 3),
                        0,
                        height - 1,
                    )
                )
                tertiary_x = int(
                    np.clip(branch_x + direction * (branch_length // 3), 0, width_px - 1)
                )
                drawer.line(
                    [(branch_x, branch_y), (tertiary_x, tertiary_y)],
                    fill=255,
                    width=max(1, width - 4),
                )

    mask = _mask_array(mask_image)
    image = _render_image(
        mask,
        polarity=polarity,
        illumination=illumination,
        noise=noise,
        salt_pepper=salt_pepper,
        rng=rng,
    )
    return image, mask


def synthetic_core_array(
    shape: tuple[int, int] = (256, 256),
    *,
    rows: int = 4,
    cols: int = 4,
    spacing: int = 64,
    radius: int = 7,
    jitter: float = 0.0,
    polarity: str = "bright",
    illumination: float = 0.0,
    noise: float = 0.0,
    salt_pepper: float = 0.0,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray, Array]:
    """Create a grid of isolated dendrite cores with known core coordinates."""
    rng = np.random.default_rng(seed)
    height, width_px = shape
    mask_image = _new_mask(shape)
    drawer = ImageDraw.Draw(mask_image)

    start_y = (height - (rows - 1) * spacing) / 2.0
    start_x = (width_px - (cols - 1) * spacing) / 2.0
    core_points: list[tuple[float, float]] = []

    for row in range(rows):
        for column in range(cols):
            center_y = start_y + row * spacing
            center_x = start_x + column * spacing
            if jitter > 0:
                center_y += float(rng.uniform(-jitter, jitter))
                center_x += float(rng.uniform(-jitter, jitter))
            center_y = float(np.clip(center_y, radius, height - radius - 1))
            center_x = float(np.clip(center_x, radius, width_px - radius - 1))
            core_points.append((center_y, center_x))
            drawer.ellipse(
                [
                    int(round(center_x - radius)),
                    int(round(center_y - radius)),
                    int(round(center_x + radius)),
                    int(round(center_y + radius)),
                ],
                fill=255,
            )

    mask = _mask_array(mask_image)
    image = _render_image(
        mask,
        polarity=polarity,
        illumination=illumination,
        noise=noise,
        salt_pepper=salt_pepper,
        rng=rng,
    )
    return image, mask, np.asarray(core_points, dtype=np.float64)


def synthetic_band_sample(
    shape: tuple[int, int] = (128, 128),
    *,
    band_width: int = 8,
    spacing: int = 32,
    n_bands: int = 3,
    polarity: str = "bright",
    illumination: float = 0.0,
    noise: float = 0.0,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Create straight bands of known width for branch-width checks."""
    rng = np.random.default_rng(seed)
    height, width_px = shape
    mask_image = _new_mask(shape)
    drawer = ImageDraw.Draw(mask_image)

    start_x = (width_px - (n_bands - 1) * spacing) // 2
    half = band_width // 2
    for index in range(n_bands):
        center_x = start_x + index * spacing
        drawer.rectangle(
            [center_x - half, 0, center_x + half - 1, height - 1],
            fill=255,
        )

    mask = _mask_array(mask_image)
    image = _render_image(
        mask,
        polarity=polarity,
        illumination=illumination,
        noise=noise,
        salt_pepper=0.0,
        rng=rng,
    )
    return image, mask


def synthetic_touching_branches(
    shape: tuple[int, int] = (128, 128),
    *,
    polarity: str = "bright",
    illumination: float = 0.0,
    noise: float = 0.0,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Create two overlapping dendrite arms for separation checks."""
    rng = np.random.default_rng(seed)
    height, width_px = shape
    mask_image = _new_mask(shape)
    drawer = ImageDraw.Draw(mask_image)

    center_y = height // 2
    drawer.rectangle([width_px // 6, center_y - 6, width_px // 2, center_y + 4], fill=255)
    drawer.rectangle([width_px // 2, center_y + 4, width_px * 5 // 6, center_y + 14], fill=255)

    mask = _mask_array(mask_image)
    image = _render_image(
        mask,
        polarity=polarity,
        illumination=illumination,
        noise=noise,
        salt_pepper=0.0,
        rng=rng,
    )
    return image, mask
