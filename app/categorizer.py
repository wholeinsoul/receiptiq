"""Receipt categorization logic"""
import json
from models import get_session, Category

def categorize_receipt_simple(vendor, total, items_text=""):
    """Simple rule-based categorization using keyword matching"""
    session = get_session()
    categories = session.query(Category).all()
    
    # Combine all text to search
    search_text = f"{vendor} {items_text}".lower()
    
    best_match = None
    best_score = 0
    
    for category in categories:
        if category.name == "Other":
            continue  # Skip "Other" unless no match found
        
        keywords = json.loads(category.keywords)
        score = 0
        
        for keyword in keywords:
            if keyword.lower() in search_text:
                score += 1
        
        if score > best_score:
            best_score = score
            best_match = category.name
    
    session.close()
    
    # If no match found, return "Other"
    if best_match is None:
        return "Other", 0.3
    
    # Calculate confidence (rough heuristic)
    confidence = min(0.5 + (best_score * 0.1), 0.95)
    
    return best_match, confidence

def categorize_receipt_ai(vendor, total, items_text="", api_key=None):
    """AI-based categorization using OpenAI"""
    if not api_key:
        # Fall back to simple categorization
        return categorize_receipt_simple(vendor, total, items_text)
    
    try:
        import openai
        openai.api_key = api_key
        
        prompt = f"""Categorize this business expense into ONE of these categories:
        
Categories: Office Supplies, Software & Subscriptions, Meals & Entertainment, Travel, 
Utilities, Professional Services, Marketing & Advertising, Equipment & Hardware, 
Shipping & Postage, Other

Expense details:
- Vendor: {vendor}
- Amount: ${total}
- Items: {items_text}

Return ONLY the category name, nothing else."""

        response = openai.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=50
        )
        
        category = response.choices[0].message.content.strip()
        
        # Validate it's a known category
        session = get_session()
        valid = session.query(Category).filter_by(name=category).first()
        session.close()
        
        if valid:
            return category, 0.9
        else:
            # If AI returned invalid category, fall back
            return categorize_receipt_simple(vendor, total, items_text)
            
    except Exception as e:
        print(f"AI categorization failed: {e}. Falling back to simple.")
        return categorize_receipt_simple(vendor, total, items_text)

def categorize_receipt(vendor, total, items_text="", use_ai=False, api_key=None):
    """Main categorization entry point"""
    if use_ai and api_key:
        return categorize_receipt_ai(vendor, total, items_text, api_key)
    else:
        return categorize_receipt_simple(vendor, total, items_text)

if __name__ == "__main__":
    # Test categorization
    test_cases = [
        ("Starbucks", 15.47, "Latte Croissant"),
        ("Microsoft Store", 99.99, "Office 365 Subscription"),
        ("Uber", 23.50, "Ride to airport"),
        ("Staples", 45.23, "Paper Pens Ink"),
        ("Amazon Web Services", 150.00, "EC2 Hosting"),
    ]
    
    for vendor, total, items in test_cases:
        category, confidence = categorize_receipt(vendor, total, items)
        print(f"{vendor}: {category} (confidence: {confidence:.2f})")
