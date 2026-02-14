"""Database models for ReceiptIQ"""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from datetime import datetime
import os

Base = declarative_base()

class Receipt(Base):
    __tablename__ = 'receipts'
    
    id = Column(Integer, primary_key=True)
    upload_date = Column(DateTime, default=datetime.now)
    file_path = Column(String(500))
    vendor = Column(String(200))
    date = Column(DateTime)
    total = Column(Float)
    tax = Column(Float)
    category = Column(String(100))
    category_confidence = Column(Float)
    raw_ocr_text = Column(Text)
    status = Column(String(50), default='pending')  # pending, processed, error
    
    items = relationship("ReceiptItem", back_populates="receipt", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Receipt(id={self.id}, vendor={self.vendor}, date={self.date}, total={self.total})>"

class ReceiptItem(Base):
    __tablename__ = 'receipt_items'
    
    id = Column(Integer, primary_key=True)
    receipt_id = Column(Integer, ForeignKey('receipts.id'))
    description = Column(String(500))
    amount = Column(Float)
    
    receipt = relationship("Receipt", back_populates="items")
    
    def __repr__(self):
        return f"<ReceiptItem(description={self.description}, amount={self.amount})>"

class Transaction(Base):
    __tablename__ = 'transactions'
    
    id = Column(Integer, primary_key=True)
    date = Column(DateTime)
    description = Column(String(500))
    amount = Column(Float)
    account = Column(String(100))
    matched_receipt_id = Column(Integer, ForeignKey('receipts.id'), nullable=True)
    
    def __repr__(self):
        return f"<Transaction(date={self.date}, description={self.description}, amount={self.amount})>"

class Category(Base):
    __tablename__ = 'categories'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True)
    keywords = Column(Text)  # JSON array as text
    
    def __repr__(self):
        return f"<Category(name={self.name})>"


# Database initialization
def init_db(db_path='data/receiptiq.db'):
    """Initialize database and create tables"""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    engine = create_engine(f'sqlite:///{db_path}')
    Base.metadata.create_all(engine)
    return engine

def get_session(db_path='data/receiptiq.db'):
    """Get database session"""
    engine = create_engine(f'sqlite:///{db_path}')
    Session = sessionmaker(bind=engine)
    return Session()

def seed_categories():
    """Add default categories to database"""
    session = get_session()
    
    default_categories = [
        {
            "name": "Office Supplies",
            "keywords": '["staples", "paper", "pens", "printer", "ink", "desk", "office depot", "amazon basics"]'
        },
        {
            "name": "Software & Subscriptions",
            "keywords": '["microsoft", "adobe", "saas", "subscription", "cloud", "hosting", "domain", "software"]'
        },
        {
            "name": "Meals & Entertainment",
            "keywords": '["restaurant", "coffee", "starbucks", "lunch", "dinner", "cafe", "bar", "food"]'
        },
        {
            "name": "Travel",
            "keywords": '["uber", "lyft", "hotel", "airline", "airbnb", "flight", "taxi", "parking", "gas"]'
        },
        {
            "name": "Utilities",
            "keywords": '["electric", "water", "internet", "phone", "verizon", "at&t", "comcast", "utility"]'
        },
        {
            "name": "Professional Services",
            "keywords": '["lawyer", "attorney", "consultant", "accountant", "cpa", "legal", "tax prep"]'
        },
        {
            "name": "Marketing & Advertising",
            "keywords": '["google ads", "facebook", "instagram", "marketing", "advertising", "promotion"]'
        },
        {
            "name": "Equipment & Hardware",
            "keywords": '["computer", "laptop", "monitor", "keyboard", "mouse", "equipment", "hardware", "tools"]'
        },
        {
            "name": "Shipping & Postage",
            "keywords": '["usps", "fedex", "ups", "shipping", "postage", "freight", "delivery"]'
        },
        {
            "name": "Other",
            "keywords": '[]'
        }
    ]
    
    for cat_data in default_categories:
        existing = session.query(Category).filter_by(name=cat_data["name"]).first()
        if not existing:
            category = Category(**cat_data)
            session.add(category)
    
    session.commit()
    session.close()

if __name__ == "__main__":
    # Initialize database and seed categories
    init_db()
    seed_categories()
    print("Database initialized successfully!")
