import math


def read_cube(path):
    """Read an IRIDAS .cube LUT file."""

    title = ""
    size = None
    dimensions = None
    domain_min = (0.0, 0.0, 0.0)
    domain_max = (1.0, 1.0, 1.0)
    table = []

    with open(path, "r", encoding="utf-8-sig") as f:
        for line_number, line in enumerate(f, 1):
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            parts = line.split()
            keyword = parts[0]

            if keyword == "TITLE":
                title = line[5:].strip().strip('"')

            elif keyword in ("LUT_1D_SIZE", "LUT_3D_SIZE"):
                if size is not None:
                    raise ValueError(
                        "Multiple LUT size declarations."
                    )

                size = int(parts[1])
                dimensions = 1 if keyword == "LUT_1D_SIZE" else 3

                if size < 2:
                    raise ValueError("Invalid LUT size.")

            elif keyword == "DOMAIN_MIN":
                domain_min = tuple(float(v) for v in parts[1:])

            elif keyword == "DOMAIN_MAX":
                domain_max = tuple(float(v) for v in parts[1:])

            else:
                try:
                    rgb = tuple(float(v) for v in parts)

                    if len(rgb) != 3:
                        raise ValueError()

                    if not all(math.isfinite(v) for v in rgb):
                        raise ValueError()

                except ValueError:
                    raise ValueError(
                        f"Invalid LUT data at line {line_number}."
                    ) from None

                table.append(rgb)

    # Validate the LUT.
    if size is None:
        raise ValueError("Missing LUT size declaration.")

    expected_count = size ** dimensions

    if len(table) != expected_count:
        raise ValueError(
            f"Expected {expected_count} LUT entries, "
            f"found {len(table)}."
        )

    if len(domain_min) != 3 or len(domain_max) != 3:
        raise ValueError("Invalid LUT domain.")

    for lo, hi in zip(domain_min, domain_max):
        if not math.isfinite(lo) or not math.isfinite(hi):
            raise ValueError("Invalid LUT domain.")

        if hi <= lo:
            raise ValueError("Invalid LUT domain range.")

    return CubeLUT(
        title,
        size,
        dimensions,
        domain_min,
        domain_max,
        table,
    )


def lerp(a, b, t):
    return a + (b - a) * t


class CubeLUT:

    def __init__(self, title, size, dimensions,
                 domain_min, domain_max, table):

        self.title = title
        self.size = size
        self.dimensions = dimensions
        self.domain_min = domain_min
        self.domain_max = domain_max
        self.table = table

    def apply(self, rgb):
        """Apply the LUT to an RGB triplet."""

        # Convert the input color to LUT grid coordinates.
        coords = []

        for i in range(3):
            v = (rgb[i] - self.domain_min[i]) / (
                self.domain_max[i] - self.domain_min[i]
            )

            v = max(0.0, min(1.0, v))
            coords.append(v * (self.size - 1))

        if self.dimensions == 1:
            return self._apply_1d(coords)
        else:
            return self._apply_3d(coords)

    def _apply_1d(self, coords):
        """Apply linear interpolation to each channel."""

        result = []

        for i in range(3):
            v = coords[i]

            lo = int(v)
            hi = min(lo + 1, self.size - 1)
            t = v - lo

            result.append(
                lerp(self.table[lo][i], self.table[hi][i], t)
            )

        return result

    def _apply_3d(self, coords):
        """Apply trilinear interpolation."""

        r, g, b = coords
        size = self.size

        r0, g0, b0 = int(r), int(g), int(b)

        r1 = min(r0 + 1, size - 1)
        g1 = min(g0 + 1, size - 1)
        b1 = min(b0 + 1, size - 1)

        tr = r - r0
        tg = g - g0
        tb = b - b0

        def sample(r, g, b):
            return self.table[r + g * size + b * size * size]

        # Retrieve the eight surrounding samples.
        c000 = sample(r0, g0, b0)
        c100 = sample(r1, g0, b0)
        c010 = sample(r0, g1, b0)
        c110 = sample(r1, g1, b0)
        c001 = sample(r0, g0, b1)
        c101 = sample(r1, g0, b1)
        c011 = sample(r0, g1, b1)
        c111 = sample(r1, g1, b1)

        result = []

        for i in range(3):

            # Interpolate along the red axis.
            c00 = lerp(c000[i], c100[i], tr)
            c10 = lerp(c010[i], c110[i], tr)
            c01 = lerp(c001[i], c101[i], tr)
            c11 = lerp(c011[i], c111[i], tr)

            # Interpolate along the green axis.
            c0 = lerp(c00, c10, tg)
            c1 = lerp(c01, c11, tg)

            # Interpolate along the blue axis.
            c = lerp(c0, c1, tb)

            result.append(c)

        return result