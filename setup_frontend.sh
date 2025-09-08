#!/bin/bash

# Kubernetes Copilot Frontend Setup Script

echo "🚀 Setting up Kubie Frontend..."

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    echo "❌ Node.js is not installed. Please install Node.js 16+ first."
    echo "   Visit: https://nodejs.org/"
    exit 1
fi

# Check Node.js version
NODE_VERSION=$(node -v | cut -d'v' -f2 | cut -d'.' -f1)
if [ "$NODE_VERSION" -lt 16 ]; then
    echo "❌ Node.js version 16+ is required. Current version: $(node -v)"
    exit 1
fi

echo "✅ Node.js $(node -v) detected"

# Navigate to frontend directory
cd frontend

# Install dependencies
echo "📦 Installing dependencies..."
npm install

if [ $? -eq 0 ]; then
    echo "✅ Dependencies installed successfully"
else
    echo "❌ Failed to install dependencies"
    exit 1
fi

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    echo "REACT_APP_API_URL=http://localhost:8000" > .env
    echo "✅ .env file created"
fi

echo ""
echo "🎉 Frontend setup complete!"
echo ""
echo "To start the frontend:"
echo "  cd frontend"
echo "  npm start"
echo ""
echo "To start the backend:"
echo "  source venv/bin/activate"
echo "  python app.py"
echo ""
echo "The frontend will be available at http://localhost:3000"
echo "The backend should be running at http://localhost:8000"
