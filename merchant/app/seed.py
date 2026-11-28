import argparse
import json
import random
from pathlib import Path

from .db import get_conn, init_db

STATIC_DIR = Path(__file__).resolve().parent / "static" / "img"

CATEGORY_SPECS = {
    "espresso_machines": {
        "label": "Espresso Machines",
        "brands": ["AromaPress", "CremaLux", "BaristaPro", "EspressoNova", "Kaffa", "RoastLine", "BeanCraft", "Mokka"],
        "models": ["Solo", "Duo", "Pro", "Max", "Mini", "Elite"],
        "price": (59.0, 499.0),
        "attrs": lambda rng: {
            "pressure_bar": rng.choice([9, 15, 19]),
            "water_tank_ml": rng.choice([600, 1000, 1800, 2500]),
            "portafilter": True,
            "milk_frother": rng.random() < 0.6,
            "programmable": rng.random() < 0.5,
        },
        "desc": "Pump-driven espresso machine with {pressure_bar} bar pressure and a {water_tank_ml} ml removable water tank.",
    },
    "headphones": {
        "label": "Headphones",
        "brands": ["SonicWave", "Auris", "EchoLab", "PureTone", "VibeAudio", "NordSound", "Hush", "Drift"],
        "models": ["One", "Air", "Studio", "Go", "X", "Lite"],
        "price": (29.0, 399.0),
        "attrs": lambda rng: {
            "type": rng.choice(["over-ear", "on-ear", "in-ear"]),
            "wireless": rng.random() < 0.7,
            "noise_cancelling": rng.random() < 0.45,
            "battery_h": rng.choice([20, 30, 40, 60]),
        },
        "desc": "{type} headphones with {battery_h} h battery life and active noise cancelling.",
    },
    "mechanical_keyboards": {
        "label": "Mechanical Keyboards",
        "brands": ["KeyForge", "TypeMaster", "ClackLab", "NordicKeys", "SwitchWerk", "Tactile", "GateronX", "OmniKey"],
        "models": ["60", "75", "TKL", "Full", "Pro", "Mini"],
        "price": (39.0, 249.0),
        "attrs": lambda rng: {
            "switch": rng.choice(["red", "blue", "brown", "speed-silver"]),
            "layout": rng.choice(["60%", "75%", "TKL", "full-size"]),
            "hot_swappable": rng.random() < 0.5,
            "backlit": rng.random() < 0.7,
            "wireless": rng.random() < 0.4,
        },
        "desc": "{layout} mechanical keyboard with {switch} switches, hot-swappable sockets and per-key backlight.",
    },
    "desk_lamps": {
        "label": "Desk Lamps",
        "brands": ["LumenCo", "BrightDesk", "HaloLight", "StudyGlow", "VoltLamp", "Clarity", "NordLjus", "Beam"],
        "models": ["Slim", "Arc", "Dome", "Clip", "Bar", "Orb"],
        "price": (19.0, 159.0),
        "attrs": lambda rng: {
            "lumens": rng.choice([400, 600, 800, 1200]),
            "color_temp_k": rng.choice([3000, 4000, 5000, 6500]),
            "dimmable": True,
            "usb_port": rng.random() < 0.6,
        },
        "desc": "Dimmable LED desk lamp with {lumens} lm output and stepless color temperature.",
    },
    "robot_vacuums": {
        "label": "Robot Vacuums",
        "brands": ["CleanBot", "SweepMaster", "DustHawk", "RoboClean", "FloorGenie", "MopMate", "VacuPro", "CleanSweep"],
        "models": ["S1", "S3", "X2", "Max", "Lite", "Ultra"],
        "price": (99.0, 699.0),
        "attrs": lambda rng: {
            "suction_pa": rng.choice([2000, 3000, 4000, 6000]),
            "mopping": rng.random() < 0.6,
            "mapping": rng.random() < 0.7,
            "bin_ml": rng.choice([300, 400, 600]),
            "runtime_min": rng.choice([90, 120, 150, 180]),
        },
        "desc": "LiDAR-mapping robot vacuum with {suction_pa} Pa suction and a {bin_ml} ml dust bin.",
    },
    "blenders": {
        "label": "Blenders",
        "brands": ["BlendForce", "NutriMix", "PowerBlend", "SmoothieLab", "VitaCrush", "KitchenAidX", "ProBlend", "MixMaster"],
        "models": ["One", "750", "Pro", "Vac", "Mini", "Max"],
        "price": (29.0, 299.0),
        "attrs": lambda rng: {
            "power_w": rng.choice([600, 900, 1200, 1500]),
            "capacity_ml": rng.choice([600, 1000, 1500, 2000]),
            "vacuum_seal": rng.random() < 0.3,
            "programs": rng.choice([1, 3, 5, 8]),
        },
        "desc": "{power_w} W blender with a {capacity_ml} ml jug and {programs} preset programs.",
    },
    "monitors": {
        "label": "Monitors",
        "brands": ["PixelView", "UltraScreen", "LumiDisplay", "SharpPanel", "ViewSonicX", "ClarityHD", "OmniView", "Nebula"],
        "models": ["24", "27", "32", "Ultra", "Pro", "Curved"],
        "price": (89.0, 649.0),
        "attrs": lambda rng: {
            "size_in": rng.choice([24, 27, 32]),
            "resolution": rng.choice(["1080p", "1440p", "4K"]),
            "refresh_hz": rng.choice([60, 75, 144, 165]),
            "panel": rng.choice(["IPS", "VA", "OLED"]),
            "hdr": rng.random() < 0.5,
        },
        "desc": "{size_in} inch {panel} monitor, {resolution} at {refresh_hz} Hz.",
    },
    "backpacks": {
        "label": "Backpacks",
        "brands": ["UrbanCarry", "TrailPack", "Commuter", "Nomad", "DayLite", "PackPro", "Wander", "CityBag"],
        "models": ["15", "20", "25", "30", "35", "Slim"],
        "price": (25.0, 189.0),
        "attrs": lambda rng: {
            "capacity_l": rng.choice([15, 18, 20, 25, 30, 35]),
            "waterproof": rng.random() < 0.5,
            "laptop_in": rng.choice([13, 14, 15, 16]),
            "usb_port": rng.random() < 0.5,
        },
        "desc": "{capacity_l} L everyday backpack with a padded {laptop_in} inch laptop sleeve.",
    },
}

REVIEW_AUTHORS = ["Marta K.", "Jonas L.", "Priya S.", "Tom W.", "Elena R.", "Sam D.", "Aisha B.", "Luca M.", "Nina H.", "Omar F.", "Julia P.", "Chris T."]

REVIEW_TITLES = {
    5: ["Absolutely love it", "Best purchase this year", "Exceeded expectations", "Five stars, no notes"],
    4: ["Very good, minor gripes", "Solid choice", "Happy with it", "Does the job well"],
    3: ["It's okay", "Mixed feelings", "Average for the price", "Fine, nothing special"],
    2: ["Disappointed", "Not worth it", "Underwhelming", "Stopped working fast"],
    1: ["Returned it", "Complete waste", "Broke immediately", "Do not buy"],
}

REVIEW_BODIES = {
    5: ["Works flawlessly every day.", "Build quality is excellent.", "Exactly what I needed.", "Quiet, fast and reliable."],
    4: ["Good value overall.", "Works well, setup took a minute.", "Happy with the purchase.", "Small learning curve but fine."],
    3: ["Works as advertised, nothing more.", "Decent for the price.", "Some features feel gimmicky.", "Average quality materials."],
    2: ["Stopped working after a month.", "Louder than expected.", "Feels cheaply made.", "Customer support was useless."],
    1: ["Arrived broken.", "Completely failed out of the box.", "Not as described at all.", "Regret buying this."],
}

CATEGORY_COLORS = {
    "espresso_machines": "#6f4e37",
    "headphones": "#3b5bdb",
    "mechanical_keyboards": "#7048e8",
    "desk_lamps": "#f08c00",
    "robot_vacuums": "#0ca678",
    "blenders": "#d6336c",
    "monitors": "#1971c2",
    "backpacks": "#5f3dc4",
}


def make_svg(name: str, category: str, price: float, sku: str) -> str:
    color = CATEGORY_COLORS.get(category, "#495057")
    safe_name = name.replace("&", "&amp;").replace("<", "&lt;")[:34]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">'
        f'<rect width="400" height="300" fill="{color}"/>'
        f'<rect x="16" y="16" width="368" height="268" fill="none" stroke="#ffffff55" stroke-width="2"/>'
        f'<text x="200" y="140" font-family="sans-serif" font-size="22" fill="#ffffff" text-anchor="middle">{safe_name}</text>'
        f'<text x="200" y="180" font-family="sans-serif" font-size="26" font-weight="bold" fill="#ffffff" text-anchor="middle">€{price:.2f}</text>'
        f'<text x="200" y="220" font-family="sans-serif" font-size="12" fill="#ffffffaa" text-anchor="middle">{sku}</text>'
        f"</svg>"
    )


def seed(db_path: str | None = None, force: bool = False) -> dict:
    init_db(db_path)
    conn = get_conn(db_path)
    if force:
        with conn:
            conn.execute("DELETE FROM reviews")
            conn.execute("DELETE FROM products")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('products', 'reviews')")
    count = conn.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"]
    if count > 0 and not force:
        conn.close()
        return {"products": count, "seeded": False}

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20240501)
    products = []
    pid = 1
    for category, spec in CATEGORY_SPECS.items():
        combos = [(b, m) for b in spec["brands"] for m in spec["models"]]
        rng.shuffle(combos)
        for i, (brand, model) in enumerate(combos[:25]):
            sku = f"{category[:3].upper()}-{pid:04d}"
            name = f"{brand} {model} {i + 1}"
            price = round(spec["price"][0] + (spec["price"][1] - spec["price"][0]) * (rng.random() ** 1.2), 2)
            stock = rng.choice([0, 0, 3, 5, 8, 12, 20, 35, 50])
            attrs = spec["attrs"](rng)
            desc = spec["desc"].format(**attrs)
            image_url = f"/static/img/{sku}.svg"
            (STATIC_DIR / f"{sku}.svg").write_text(make_svg(name, category, price, sku), encoding="utf-8")
            products.append((sku, name, category, price, stock, desc, json.dumps(attrs), image_url))
            pid += 1

    with conn:
        conn.executemany(
            "INSERT INTO products (sku, name, category, price, stock, description, attributes, image_url) VALUES (?,?,?,?,?,?,?,?)",
            products,
        )
        review_rows = []
        for (p_id,) in conn.execute("SELECT id FROM products").fetchall():
            for _ in range(rng.randint(3, 8)):
                rating = rng.choices([5, 4, 3, 2, 1], weights=[4, 4, 3, 2, 1])[0]
                review_rows.append(
                    (
                        p_id,
                        rng.choice(REVIEW_AUTHORS),
                        rating,
                        rng.choice(REVIEW_TITLES[rating]),
                        rng.choice(REVIEW_BODIES[rating]),
                    )
                )
        conn.executemany(
            "INSERT INTO reviews (product_id, author, rating, title, body) VALUES (?,?,?,?,?)",
            review_rows,
        )
    total = conn.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"]
    reviews = conn.execute("SELECT COUNT(*) AS c FROM reviews").fetchone()["c"]
    conn.close()
    return {"products": total, "reviews": reviews, "seeded": True}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    result = seed(db_path=args.db, force=args.force)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
