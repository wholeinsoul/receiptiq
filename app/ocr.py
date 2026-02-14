"""OCR processing for receipts"""
import re
from datetime import datetime
from PIL import Image
from dateutil import parser as date_parser

# Use EasyOCR (pure Python, no system deps) with Tesseract as fallback
_reader = None

def _get_reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    return _reader

def preprocess_image(image_path):
    """Preprocess image for better OCR results"""
    img = Image.open(image_path)
    if img.mode != 'RGB':
        img = img.convert('RGB')
    max_size = 2000
    if max(img.size) > max_size:
        ratio = max_size / max(img.size)
        new_size = tuple([int(x * ratio) for x in img.size])
        img = img.resize(new_size, Image.Resampling.LANCZOS)
    return img

def extract_text_from_image(image_path):
    """Extract text from receipt image using EasyOCR (or Tesseract fallback)"""
    try:
        reader = _get_reader()
        results = reader.readtext(image_path, detail=0)
        return "\n".join(results)
    except Exception:
        pass
    # Fallback to tesseract if available
    try:
        import pytesseract
        img = preprocess_image(image_path)
        return pytesseract.image_to_string(img)
    except Exception as e:
        raise Exception(f"OCR failed: {str(e)}")

def parse_receipt_text(text):
    """Parse OCR text to extract structured data"""
    data = {
        "vendor": None,
        "date": None,
        "total": None,
        "tax": None,
        "items": [],
        "raw_text": text
    }
    
    # Extract vendor (usually first substantive line)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if lines:
        # Vendor is usually in the first few lines
        for line in lines[:5]:
            if len(line) > 3 and not line.replace('.', '').replace('$', '').isdigit():
                data["vendor"] = line
                break
    
    # Extract total amount
    # Look for patterns like "TOTAL $15.47" or "Total: 15.47"
    total_patterns = [
        r'total[:\s]*\$?\s*(\d+\.\d{2})',
        r'amount[:\s]*\$?\s*(\d+\.\d{2})',
        r'balance[:\s]*\$?\s*(\d+\.\d{2})',
    ]
    for pattern in total_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["total"] = float(match.group(1))
            break
    
    # If no labeled total found, look for largest dollar amount
    if not data["total"]:
        amounts = re.findall(r'\$?(\d+\.\d{2})', text)
        if amounts:
            amounts_float = [float(a) for a in amounts]
            data["total"] = max(amounts_float)
    
    # Extract tax
    tax_patterns = [
        r'tax[:\s]*\$?\s*(\d+\.\d{2})',
        r'sales tax[:\s]*\$?\s*(\d+\.\d{2})',
        r'hst[:\s]*\$?\s*(\d+\.\d{2})',
        r'gst[:\s]*\$?\s*(\d+\.\d{2})',
    ]
    for pattern in tax_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["tax"] = float(match.group(1))
            break
    
    # Extract date
    # Look for common date formats
    date_patterns = [
        r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',
        r'\d{4}[/-]\d{1,2}[/-]\d{1,2}',
        r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}[,\s]+\d{2,4}',
    ]
    for pattern in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                date_str = match.group(0)
                data["date"] = date_parser.parse(date_str, fuzzy=True)
                break
            except:
                pass
    
    # Extract line items (simplified - looking for description + amount patterns)
    # Pattern: text followed by price
    item_pattern = r'([A-Za-z][A-Za-z\s]{2,30})\s+\$?(\d+\.\d{2})'
    items = re.findall(item_pattern, text)
    for desc, amount in items:
        # Filter out likely false positives
        if 'total' not in desc.lower() and 'tax' not in desc.lower():
            data["items"].append({
                "description": desc.strip(),
                "amount": float(amount)
            })
    
    return data

def process_receipt(image_path):
    """Complete OCR processing pipeline"""
    # Extract text
    text = extract_text_from_image(image_path)
    
    # Parse text into structured data
    data = parse_receipt_text(text)
    
    return data

if __name__ == "__main__":
    # Test with sample receipt
    import sys
    if len(sys.argv) > 1:
        result = process_receipt(sys.argv[1])
        print("OCR Result:")
        print(f"Vendor: {result['vendor']}")
        print(f"Date: {result['date']}")
        print(f"Total: ${result['total']}")
        print(f"Tax: ${result['tax']}")
        print(f"Items: {len(result['items'])}")
        for item in result['items']:
            print(f"  - {item['description']}: ${item['amount']}")
    else:
        print("Usage: python ocr.py <receipt_image_path>")
