import re

def mask_aadhaar(text):
    pattern = r"\b\d{4}\s?\d{4}\s?\d{4}\b"
    match = re.search(pattern, text)
    if match:
        aadhaar = match.group()
        digits = re.sub(r"\D", "", aadhaar)
        return "XXXX XXXX " + digits[-4:]
    return None
