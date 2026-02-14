#!/bin/bash

echo "🧾 ReceiptIQ Setup Script"
echo "========================"
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version

# Install Tesseract (macOS)
echo ""
echo "Installing Tesseract OCR..."
if command -v brew &> /dev/null; then
    brew install tesseract || echo "Tesseract already installed or Homebrew not available"
else
    echo "⚠️  Homebrew not found. Please install Tesseract manually:"
    echo "   macOS: brew install tesseract"
    echo "   Ubuntu: sudo apt-get install tesseract-ocr"
    echo "   Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki"
fi

# Install Python dependencies
echo ""
echo "Installing Python packages..."
pip3 install -r requirements.txt

# Initialize database
echo ""
echo "Initializing database..."
python3 app/models.py

echo ""
echo "✅ Setup complete!"
echo ""
echo "To run the app:"
echo "  streamlit run app/main.py"
echo ""
echo "Or with Docker:"
echo "  docker-compose up"
echo ""
