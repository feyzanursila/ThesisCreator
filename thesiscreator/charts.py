from io import BytesIO

from PIL import Image, ImageDraw, ImageFont


def chart_blocks(title, years, results, number, *, differences, note):
    primary_unit = "yüzde puan" if differences else "%"
    names = [(name, unit) for name, _, unit in results[years[0]] if unit == primary_unit]
    panel_values = {y: {name: value for name, value, unit in results[y] if unit == primary_unit} for y in years}
    for i in range(0, len(names), 3):
        panels = names[i:i + 3]
        for j in range(0, len(years), 8):
            group = years[j:j + 8]
            alt = [title]
            for name, unit in panels:
                values = ", ".join(f"{y} {number(panel_values[y][name])}" for y in group)
                alt.append(f"{name} ({unit}) {values}")
            if note:
                alt.append(note)
            legend = ", ".join(f"{position}. {name} ({unit})"
                               for position, (name, unit) in enumerate(panels, 1))
            yield {
                "tur": "sekil",
                "png": render(group, panels, panel_values, number),
                "baslik": f"{title} · {legend}",
                "alternatif_metin": ". ".join(alt),
            }


def render(years, panels, values, number):
    width = 1200
    baseline = 128 + len(years) * 42
    picture = Image.new("RGB", (width, baseline + 54), "white")
    draw = ImageDraw.Draw(picture)
    heading = ImageFont.load_default(size=32)
    text = ImageFont.load_default(size=23)
    small = ImageFont.load_default(size=21)
    ink, grid, blue, orange = "#172536", "#dce2e8", "#315f86", "#a45125"
    # Keep labels in Word to preserve Unicode and accessibility across rendering hosts.
    draw.text((28, 20), " / ".join(map(str, years)), font=heading, fill=ink)
    panel_width = (width - 50) // len(panels)
    min_tick = -100 if any(values[y][name] < 0 for y in years for name, _ in panels) else 0
    ticks = (-100, -50, 0, 50, 100) if min_tick < 0 else (0, 25, 50, 75, 100)
    for i, (name, unit) in enumerate(panels):
        left = 28 + i * panel_width
        start = left + 64
        stop = left + panel_width - 135

        def x(value):
            return start + round((value - min_tick) * (stop - start) / (100 - min_tick))

        axis_unit = "yp" if unit == "yüzde puan" else "%"
        draw.text((left, 76), f"{i + 1} ({axis_unit})", font=text, fill=ink)
        for tick in ticks:
            coordinate = x(tick)
            draw.line((coordinate, 119, coordinate, baseline), fill=ink if tick == 0 else grid)
            draw.text((coordinate, baseline + 10), str(tick), font=small, fill=ink, anchor="mt")
        for row, y in enumerate(years):
            pos = 128 + row * 42
            value = values[y][name]
            draw.text((left, pos + 14), str(y), font=small, fill=ink, anchor="lm")
            a, b = sorted((x(0), x(value)))
            draw.rectangle((a, pos, b, pos + 28), fill=blue if value >= 0 else orange)
            draw.text((left + panel_width - 12, pos + 14), number(value).replace("−", "-"),
                      font=small, fill=ink, anchor="rm")
    target = BytesIO()
    picture.save(target, format="PNG")
    return target.getvalue()
