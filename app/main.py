"""ReceiptIQ - Automated Receipt Processing System"""
import streamlit as st
import os
from datetime import datetime
import pandas as pd
from PIL import Image

# Import our modules
from models import init_db, get_session, Receipt, ReceiptItem, seed_categories
from ocr import process_receipt
from categorizer import categorize_receipt

# Initialize database
if not os.path.exists('data/receiptiq.db'):
    init_db()
    seed_categories()

# Page config
st.set_page_config(
    page_title="ReceiptIQ - Automated Expense Tracking",
    page_icon="🧾",
    layout="wide"
)

# Sidebar
st.sidebar.title("🧾 ReceiptIQ")
st.sidebar.markdown("**Automated Receipt Processing**")
page = st.sidebar.radio("Navigation", ["Upload Receipts", "View Receipts", "Export Data", "Settings"])

st.sidebar.markdown("---")
st.sidebar.markdown("### Stats")
session = get_session()
total_receipts = session.query(Receipt).count()
processed_receipts = session.query(Receipt).filter_by(status='processed').count()
st.sidebar.metric("Total Receipts", total_receipts)
st.sidebar.metric("Processed", processed_receipts)
session.close()

# Main content
if page == "Upload Receipts":
    st.title("📤 Upload Receipts")
    st.markdown("Upload receipt images to automatically extract and categorize expenses.")
    
    # File uploader
    uploaded_files = st.file_uploader(
        "Drop receipt images here",
        type=['png', 'jpg', 'jpeg', 'pdf'],
        accept_multiple_files=True
    )
    
    # AI toggle
    use_ai = st.checkbox("Use AI for categorization (requires OpenAI API key)", value=False)
    api_key = None
    if use_ai:
        api_key = st.text_input("OpenAI API Key", type="password")
    
    if uploaded_files:
        st.markdown(f"**{len(uploaded_files)} file(s) uploaded**")
        
        if st.button("Process Receipts"):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            for idx, uploaded_file in enumerate(uploaded_files):
                status_text.text(f"Processing {uploaded_file.name}...")
                
                # Save file
                file_path = f"data/receipts/{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uploaded_file.name}"
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                
                with open(file_path, 'wb') as f:
                    f.write(uploaded_file.getbuffer())
                
                try:
                    # Process with OCR
                    ocr_result = process_receipt(file_path)
                    
                    # Categorize
                    items_text = " ".join([item['description'] for item in ocr_result.get('items', [])])
                    category, confidence = categorize_receipt(
                        ocr_result.get('vendor', ''),
                        ocr_result.get('total', 0),
                        items_text,
                        use_ai=use_ai,
                        api_key=api_key
                    )
                    
                    # Save to database
                    session = get_session()
                    receipt = Receipt(
                        file_path=file_path,
                        vendor=ocr_result.get('vendor'),
                        date=ocr_result.get('date'),
                        total=ocr_result.get('total'),
                        tax=ocr_result.get('tax'),
                        category=category,
                        category_confidence=confidence,
                        raw_ocr_text=ocr_result.get('raw_text'),
                        status='processed'
                    )
                    session.add(receipt)
                    session.flush()  # Get receipt.id
                    
                    # Add items
                    for item in ocr_result.get('items', []):
                        receipt_item = ReceiptItem(
                            receipt_id=receipt.id,
                            description=item['description'],
                            amount=item['amount']
                        )
                        session.add(receipt_item)
                    
                    session.commit()
                    session.close()
                    
                    status_text.text(f"✅ Processed {uploaded_file.name}")
                    
                except Exception as e:
                    # Save with error status
                    session = get_session()
                    receipt = Receipt(
                        file_path=file_path,
                        status='error',
                        raw_ocr_text=str(e)
                    )
                    session.add(receipt)
                    session.commit()
                    session.close()
                    
                    status_text.text(f"❌ Error processing {uploaded_file.name}: {str(e)}")
                
                progress_bar.progress((idx + 1) / len(uploaded_files))
            
            st.success(f"✅ Processed {len(uploaded_files)} receipt(s)!")
            st.balloons()

elif page == "View Receipts":
    st.title("📋 View Receipts")
    
    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        category_filter = st.selectbox("Filter by Category", ["All"] + [
            "Office Supplies", "Software & Subscriptions", "Meals & Entertainment",
            "Travel", "Utilities", "Professional Services", "Marketing & Advertising",
            "Equipment & Hardware", "Shipping & Postage", "Other"
        ])
    with col2:
        status_filter = st.selectbox("Filter by Status", ["All", "processed", "pending", "error"])
    with col3:
        sort_by = st.selectbox("Sort by", ["Date (newest first)", "Date (oldest first)", "Amount (high to low)", "Amount (low to high)"])
    
    # Get receipts
    from sqlalchemy.orm import joinedload
    session = get_session()
    query = session.query(Receipt).options(joinedload(Receipt.items))
    
    if category_filter != "All":
        query = query.filter_by(category=category_filter)
    if status_filter != "All":
        query = query.filter_by(status=status_filter)
    
    if "newest" in sort_by:
        query = query.order_by(Receipt.date.desc())
    elif "oldest" in sort_by:
        query = query.order_by(Receipt.date.asc())
    elif "high to low" in sort_by:
        query = query.order_by(Receipt.total.desc())
    else:
        query = query.order_by(Receipt.total.asc())
    
    receipts = query.all()
    session.close()
    
    st.markdown(f"**Found {len(receipts)} receipt(s)**")
    
    # Display receipts
    for receipt in receipts:
        with st.expander(f"{receipt.vendor or 'Unknown'} - ${receipt.total or 0:.2f} - {receipt.date.strftime('%Y-%m-%d') if receipt.date else 'No date'}"):
            col1, col2 = st.columns([1, 2])
            
            with col1:
                # Display receipt image
                if receipt.file_path and os.path.exists(receipt.file_path):
                    try:
                        img = Image.open(receipt.file_path)
                        st.image(img, caption=receipt.vendor, use_container_width=True)
                    except:
                        st.write("Image not available")
            
            with col2:
                st.markdown(f"**Vendor:** {receipt.vendor or 'N/A'}")
                st.markdown(f"**Date:** {receipt.date.strftime('%Y-%m-%d') if receipt.date else 'N/A'}")
                st.markdown(f"**Total:** ${receipt.total or 0:.2f}")
                st.markdown(f"**Tax:** ${receipt.tax or 0:.2f}")
                confidence_str = f"{receipt.category_confidence:.0%}" if receipt.category_confidence else "N/A"
                st.markdown(f"**Category:** {receipt.category or 'N/A'} ({confidence_str} confidence)")
                st.markdown(f"**Status:** {receipt.status}")
                
                # Show items
                if receipt.items:
                    st.markdown("**Line Items:**")
                    for item in receipt.items:
                        st.markdown(f"- {item.description}: ${item.amount:.2f}")

elif page == "Export Data":
    st.title("📊 Export Data")
    st.markdown("Export your receipts for accounting software or tax preparation.")
    
    # Date range filter
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=datetime(2026, 1, 1))
    with col2:
        end_date = st.date_input("End Date", value=datetime.now())
    
    # Get receipts
    session = get_session()
    receipts = session.query(Receipt).filter(
        Receipt.date >= start_date,
        Receipt.date <= end_date,
        Receipt.status == 'processed'
    ).all()
    session.close()
    
    if receipts:
        # Create DataFrame
        data = []
        for receipt in receipts:
            data.append({
                "Date": receipt.date.strftime('%Y-%m-%d') if receipt.date else '',
                "Vendor": receipt.vendor or '',
                "Category": receipt.category or '',
                "Amount": receipt.total or 0,
                "Tax": receipt.tax or 0,
                "Net": (receipt.total or 0) - (receipt.tax or 0)
            })
        
        df = pd.DataFrame(data)
        
        # Show preview
        st.markdown(f"**{len(receipts)} receipts in date range**")
        st.dataframe(df)
        
        # Summary by category
        st.markdown("### Summary by Category")
        summary = df.groupby('Category')['Amount'].sum().sort_values(ascending=False)
        st.bar_chart(summary)
        
        # Download button
        csv = df.to_csv(index=False)
        st.download_button(
            label="📥 Download CSV",
            data=csv,
            file_name=f"receipts_{start_date}_{end_date}.csv",
            mime="text/csv"
        )
    else:
        st.info("No receipts found in selected date range.")

elif page == "Settings":
    st.title("⚙️ Settings")
    
    st.markdown("### Categories")
    st.markdown("Manage expense categories and keywords for automatic categorization.")
    
    session = get_session()
    from models import Category
    categories = session.query(Category).all()
    
    for category in categories:
        with st.expander(category.name):
            st.json(category.keywords)
    
    session.close()
    
    st.markdown("---")
    st.markdown("### Database")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Reset Database"):
            if st.checkbox("⚠️ Are you sure? This will delete all data!"):
                os.remove('data/receiptiq.db')
                init_db()
                seed_categories()
                st.success("Database reset successfully!")
                st.rerun()
    
    with col2:
        st.metric("Database Size", f"{os.path.getsize('data/receiptiq.db') / 1024:.2f} KB")

# Footer
st.markdown("---")
st.markdown("**ReceiptIQ** - Built for the Overnight Challenge | Save hours on expense tracking 🚀")
