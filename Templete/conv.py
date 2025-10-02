import os
import datetime
import json
from PIL import Image, ImageDraw, ImageFont

# ========================
# Config
# ========================
TEMPLATE_PATH = "template.jpg"
PHOTO_PATH = "passport.jpg"
OUTPUT_FOLDER = "outputs"
COUNTER_FILE = "counter.json"

# Boxes (clicked coords)
PHOTO_BOX = (9, 378, 223, 549)      # x1,y1,x2,y2
SERIAL_BOX = (11, 148, 50, 303)     # x1,y1,x2,y2

# Font (Windows এ default PIL font use হবে)
MAX_FONT_SIZE = 200


# ========================
# Helper Functions
# ========================

def to_base36(num: int) -> str:
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    result = ""
    while num:
        num, r = divmod(num, 36)
        result = chars[r] + result
    return result or "0"


def load_counter():
    if os.path.exists(COUNTER_FILE):
        with open(COUNTER_FILE, "r") as f:
            return json.load(f)
    return {"date": None, "count": 0}


def save_counter(data):
    with open(COUNTER_FILE, "w") as f:
        json.dump(data, f)


def generate_code():
    today_str = datetime.datetime.now().strftime("%Y%m%d")
    today_num = int(today_str)
    today_base36 = to_base36(today_num)

    counter = load_counter()

    # Reset daily
    if counter["date"] != today_str:
        counter["date"] = today_str
        counter["count"] = 1
    else:
        counter["count"] += 1

    serial_hex = f"{counter['count']:02X}"

    save_counter(counter)

    return f"NC-{today_base36}{serial_hex}"


# ========================
# Main Processing
# ========================
def make_card(template_path, photo_path, output_folder):
    # Load template
    template = Image.open(template_path).convert("RGBA")

    # Load photo
    photo = Image.open(photo_path).convert("RGBA")

    # Rotate CW90
    photo = photo.rotate(-90, expand=True)

    # Resize to fill box
    pw = PHOTO_BOX[2] - PHOTO_BOX[0]
    ph = PHOTO_BOX[3] - PHOTO_BOX[1]
    photo = photo.resize((pw, ph))

    # Paste photo
    template.paste(photo, (PHOTO_BOX[0], PHOTO_BOX[1]), photo)

    # Generate serial code
    serial_number = generate_code()

    # Serial box dims
    sw = SERIAL_BOX[2] - SERIAL_BOX[0]
    sh = SERIAL_BOX[3] - SERIAL_BOX[1]

    # Make transparent image for text
    text_img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_img)

    # Auto scale font
    font_size = MAX_FONT_SIZE
    while font_size > 5:
        font = ImageFont.truetype("arial.ttf", font_size)  # Windows default Arial
        bbox = draw.textbbox((0, 0), serial_number, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= sw and th <= sh:
            break
        font_size -= 1

    # Draw centered text
    tx = (sw - tw) // 2
    ty = (sh - th) // 2
    draw.text((tx, ty), serial_number, font=font, fill=(0, 0, 0))

    # Rotate CW90
    rotated_text = text_img.rotate(-90, expand=True)

    # Paste in template
    px = SERIAL_BOX[0] + (sw - rotated_text.width) // 2
    py = SERIAL_BOX[1] + (sh - rotated_text.height) // 2
    template.paste(rotated_text, (px, py), rotated_text)

    # Ensure output folder
    os.makedirs(output_folder, exist_ok=True)

    # Final filename
    filename = f"{serial_number}.png"
    output_path = os.path.join(output_folder, filename)

    # Save
    template.save(output_path)
    print("✅ Card ready:", output_path)


# ========================
# Run
# ========================
if __name__ == "__main__":
    make_card(TEMPLATE_PATH, PHOTO_PATH, OUTPUT_FOLDER)
