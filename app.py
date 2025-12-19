# from flask import Flask, request, send_file, jsonify
# import pytesseract
# from pytesseract import Output
# from PIL import Image, ImageDraw
# import re
# import io
# pytesseract.pytesseract.tesseract_cmd = r"C:\Users\20686\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"

# app = Flask(__name__)

# @app.route("/api/mask-aadhaar", methods=["POST"])
# def mask_aadhaar():
#     if "file" not in request.files:
#         return jsonify({"error": "File missing"}), 400

#     file = request.files["file"]
#     img = Image.open(file).convert("RGB")
#     draw = ImageDraw.Draw(img)

#     data = pytesseract.image_to_data(img, output_type=Output.DICT)

#     words = data["text"]
#     n = len(words)

#     for i in range(n - 2):
#         w1 = re.sub(r"\D", "", words[i])
#         w2 = re.sub(r"\D", "", words[i + 1])
#         w3 = re.sub(r"\D", "", words[i + 2])

#         if len(w1) == 4 and len(w2) == 4 and len(w3) == 4:
#             aadhaar = w1 + w2 + w3
#             last4 = w3

#             # 🔥 Bounding box merge
#             x1 = min(data["left"][i], data["left"][i+1], data["left"][i+2])
#             y1 = min(data["top"][i], data["top"][i+1], data["top"][i+2])

#             x2 = max(
#                 data["left"][i] + data["width"][i],
#                 data["left"][i+1] + data["width"][i+1],
#                 data["left"][i+2] + data["width"][i+2],
#             )

#             y2 = max(
#                 data["top"][i] + data["height"][i],
#                 data["top"][i+1] + data["height"][i+1],
#                 data["top"][i+2] + data["height"][i+2],
#             )

#             # 🔥 Black mask
#             draw.rectangle([x1, y1, x2, y2], fill="black")

#             # 🔥 Write masked Aadhaar
#             draw.text(
#                 (x1 + 5, y1 + 5),
#                 f"XXXX XXXX {last4}",
#                 fill="white"
#             )

#             output = io.BytesIO()
#             img.save(output, format="PNG")
#             output.seek(0)

#             return send_file(
#                 output,
#                 download_name="masked_aadhaar.png",
#                 as_attachment=True
#             )

#     return jsonify({"error": "Aadhaar number not detected"}), 400


# if __name__ == "__main__":
#     app.run(debug=True)




from flask import Flask, request, send_file, jsonify
import cv2
import pytesseract
import numpy as np
from PIL import Image
import re
import io

app = Flask(__name__)

# ------------------ Aadhaar Verhoeff Checksum ------------------
d_table = [
    [0,1,2,3,4,5,6,7,8,9],
    [1,2,3,4,0,6,7,8,9,5],
    [2,3,4,0,1,7,8,9,5,6],
    [3,4,0,1,2,8,9,5,6,7],
    [4,0,1,2,3,9,5,6,7,8],
    [5,9,8,7,6,0,4,3,2,1],
    [6,5,9,8,7,1,0,4,3,2],
    [7,6,5,9,8,2,1,0,4,3],
    [8,7,6,5,9,3,2,1,0,4],
    [9,8,7,6,5,4,3,2,1,0]
]

p_table = [
    [0,1,2,3,4,5,6,7,8,9],
    [1,5,7,6,2,8,3,0,9,4],
    [5,8,0,3,7,9,6,1,4,2],
    [8,9,1,6,0,4,3,5,2,7],
    [9,4,5,3,1,2,6,8,7,0],
    [4,2,8,6,5,7,3,9,0,1],
    [2,7,9,3,8,0,6,4,1,5],
    [7,0,4,6,9,1,3,2,5,8]
]

def validate_aadhaar(num):
    c = 0
    num = list(map(int, reversed(num)))
    for i, digit in enumerate(num):
        c = d_table[c][p_table[i % 8][digit]]
    return c == 0

# ------------------ API ------------------
@app.route("/api/mask-aadhaar", methods=["POST"])
def mask_aadhaar():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    image = Image.open(file).convert("RGB")
    img = np.array(image)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)

    data = pytesseract.image_to_data(gray, output_type=pytesseract.Output.DICT)

    aadhaar_boxes = []
    text_joined = " ".join(data["text"])

    matches = re.findall(r"\b\d{4}\s\d{4}\s\d{4}\b", text_joined)

    valid_aadhaar = None
    for m in matches:
        clean = m.replace(" ", "")
        if validate_aadhaar(clean):
            valid_aadhaar = m
            break

    if not valid_aadhaar:
        return jsonify({"error": "Aadhaar number not detected"}), 400

    parts = valid_aadhaar.split()

    for i, word in enumerate(data["text"]):
        if word.strip() in parts:
            x = data["left"][i]
            y = data["top"][i]
            w = data["width"][i]
            h = data["height"][i]
            aadhaar_boxes.append((x, y, w, h))

    if not aadhaar_boxes:
        return jsonify({"error": "Bounding box not found"}), 400

    x_min = min(b[0] for b in aadhaar_boxes)
    y_min = min(b[1] for b in aadhaar_boxes)
    x_max = max(b[0] + b[2] for b in aadhaar_boxes)
    y_max = max(b[1] + b[3] for b in aadhaar_boxes)

    # Mask only first 8 digits area
    mask_width = int((x_max - x_min) * 0.67)
    cv2.rectangle(img, (x_min, y_min), (x_min + mask_width, y_max), (0, 0, 0), -1)

    final_img = Image.fromarray(img)
    buf = io.BytesIO()
    final_img.save(buf, format="PNG")
    buf.seek(0)

    return send_file(buf, mimetype="image/png")
    

if __name__ == "__main__":
    app.run(debug=True)
