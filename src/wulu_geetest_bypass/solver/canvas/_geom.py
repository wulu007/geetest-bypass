from __future__ import annotations

from ...parser.scene import ShapeLayer


def transform_centroid(
    base: tuple[int, ...], frame: tuple[int, ...]
) -> tuple[float, float]:
    """Compute the transformed polygon centroid in canvas pixel coordinates."""
    a, b, c, d = frame[0] / 100, frame[1] / 100, frame[2] / 100, frame[3] / 100
    tx, ty = frame[4] / 10, frame[5] / 10

    pts: list[tuple[float, float]] = []
    k = 0
    while k < len(base):
        cnt = base[k]
        k += 1
        px = py = 0
        for _ in range(cnt):
            px += base[k]
            py += base[k + 1]
            k += 2
            x, y = px / 10, py / 10
            pts.append((a * x + c * y + tx, b * x + d * y + ty))

    if not pts:
        return tx, ty
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)


def layer_points(layer: ShapeLayer) -> list[tuple[int, int]]:
    return [pt for poly in layer.points for pt in poly]


def layer_centroid(layer: ShapeLayer) -> tuple[float, float]:
    pts = layer_points(layer)
    n = len(pts)
    return (
        sum(x for x, _ in pts) / n / 10,
        sum(y for _, y in pts) / n / 10,
    )


def layer_bbox(layer: ShapeLayer) -> tuple[float, float, float, float]:
    pts = layer_points(layer)
    xs = [x / 10 for x, _ in pts]
    ys = [y / 10 for _, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


def point_in_poly(x: float, y: float, poly: tuple[tuple[int, int], ...]) -> bool:
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i][0] / 10, poly[i][1] / 10
        xj, yj = poly[j][0] / 10, poly[j][1] / 10
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def point_in_layer(x: float, y: float, layer: ShapeLayer) -> bool:
    return any(point_in_poly(x, y, poly) for poly in layer.points)
