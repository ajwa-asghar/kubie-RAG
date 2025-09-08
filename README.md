# Kubernetes Copilot Backend

An AI-powered Kubernetes documentation assistant built with FastAPI and Google's Gemini API. This backend provides intelligent answers to Kubernetes questions using retrieval-augmented generation (RAG) with ChromaDB for document storage and semantic search.

## Features

- **Plain-English Queries**: Ask questions about Kubernetes in natural language
- **Intelligent Responses**: Get explanations, YAML snippets, comparisons, and step-by-step walkthroughs
- **Source Citations**: All responses include references to official Kubernetes documentation
- **Code Extraction**: Automatically extracts and preserves YAML/code blocks from documentation
- **Semantic Search**: Uses Google's text-embedding-004 for intelligent document retrieval

## Architecture

- **FastAPI**: Modern, fast web framework for building APIs
- **ChromaDB**: Vector database for storing and retrieving document embeddings
- **Google Gemini**: Large language model for generating responses
- **Google Embeddings**: text-embedding-004 model for semantic search

## Setup

### Prerequisites

- Python 3.8+
- Google API key with access to Gemini and Embeddings API

### Installation

1. **Clone and navigate to the project:**
   ```bash
   cd /home/ajwa-asghar/Documents/kubie
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env and add your Google API key
   ```

4. **Add Kubernetes documentation:**
   - Place your Kubernetes Markdown documentation files in the `docs/` folder
   - The system will automatically process `.md` files

### Running the Application

1. **Start the FastAPI server:**
   ```bash
   python app.py
   ```
   The API will be available at `http://localhost:8000`

2. **Ingest documentation:**
   ```bash
   curl -X POST "http://localhost:8000/ingest"
   ```

3. **Chat with the assistant:**
   ```bash
   curl -X POST "http://localhost:8000/chat" \
        -H "Content-Type: application/json" \
        -d '{"question": "How do I create a pod with resource limits?"}'
   ```

## API Endpoints

### `GET /`
Root endpoint with API information.

### `POST /ingest`
Runs the document ingestion pipeline to process and store Kubernetes documentation.

**Response:**
```json
{
  "message": "Document ingestion completed successfully",
  "total_chunks": 1315
}
```

### `POST /chat`
Chat endpoint for asking questions about Kubernetes with AI-powered responses.

**Request:**
```json
{
  "question": "How do I create a pod with resource limits?"
}
```

**Response:**
```json
{
  "answer": "To create a pod with resource limits...",
  "sources": [
    {
      "title": "Pod Configuration",
      "url": "https://kubernetes.io/docs/sample-pod-config",
      "section": "Resource Management"
    }
  ]
}
```

### `POST /search`
Search endpoint that returns relevant documents without AI generation (useful when API quota is exceeded).

**Request:**
```json
{
  "question": "What is a pod?"
}
```

**Response:**
```json
{
  "query": "What is a pod?",
  "results": [
    {
      "title": "Pods",
      "section": "Concepts",
      "url": "https://kubernetes.io/docs/concepts/workloads/pods/",
      "content": "A Pod is the smallest deployable unit...",
      "similarity_score": 0.95
    }
  ],
  "total_found": 5
}
```

### `GET /health`
Health check endpoint showing system status.

**Response:**
```json
{
  "status": "healthy",
  "collection_status": "connected",
  "total_documents": 1315
}
```

## Document Processing

The ingestion script (`ingest.py`) processes Kubernetes documentation by:

1. **Loading** Markdown files from the `docs/` folder
2. **Splitting** content into 500-1000 token chunks with overlap
3. **Extracting** YAML and code blocks separately
4. **Generating** embeddings using Google's text-embedding-004
5. **Storing** in ChromaDB with metadata (title, URL, section, code_blocks)

## Response Format

The assistant provides structured responses including:

- **Explanations** in simple English
- **YAML/code snippets** when relevant (wrapped in triple backticks)
- **Comparisons** in Markdown tables
- **Walkthroughs** as numbered steps
- **Source citations** with URLs to official documentation

## Guardrails

- If retrieval fails, responds: "I couldn't find this in Kubernetes docs."
- Never hallucinates API fields or configurations
- Always wraps YAML/code in triple backticks with language specification
- Provides source citations for all information

## Frontend

A beautiful React frontend is included for the Kubernetes Copilot. The frontend provides an elegant chat interface with code highlighting, source citations, and responsive design.

### Quick Setup

```bash
# Run the setup script
./setup_frontend.sh

# Start the backend (in one terminal)
source venv/bin/activate && python app.py

# Start the frontend (in another terminal)
cd frontend && npm start
```

The frontend will be available at `http://localhost:3000` and automatically connects to the backend.

### Frontend Features

- **Modern Chat Interface**: Clean, professional design with smooth animations
- **Code Highlighting**: Automatic syntax highlighting for YAML, bash, and other code blocks
- **Source Citations**: Displays sources from official Kubernetes documentation
- **Smart Fallbacks**: Graceful handling when API quota is exceeded
- **Responsive Design**: Works perfectly on desktop and mobile devices

## Testing

### Run Demo Script
Test the retrieval functionality without requiring the Gemini API:

```bash
python demo_retrieval.py
```

### Run System Tests
Test all endpoints and functionality:

```bash
# Start the server
python app.py

# In another terminal, run tests
python test_system.py
```

### Test Individual Endpoints

```bash
# Health check
curl http://localhost:8000/health

# Search (no AI required)
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is a pod?"}'

# Chat (with fallback when quota exceeded)
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{"question": "How do I create a deployment?"}'
```

## Development

### Project Structure

```
kubie/
├── app.py              # FastAPI backend
├── ingest.py           # Document ingestion script
├── requirements.txt    # Python dependencies
├── docs/              # Kubernetes documentation files
├── chroma_db/         # ChromaDB storage (auto-created)
├── frontend/          # React frontend
│   ├── src/
│   │   ├── App.tsx
│   │   ├── KubieChat.tsx
│   │   └── styles.css
│   ├── public/
│   ├── package.json
│   └── README.md
├── demo_retrieval.py   # Demo script
├── test_system.py     # System tests
├── setup_frontend.sh  # Frontend setup script
├── .env               # Environment variables
├── .gitignore         # Git ignore rules
└── README.md          # This file
```

### Adding Documentation

1. Place Markdown files in the `docs/` folder
2. Run the ingestion endpoint: `POST /ingest`
3. The system will automatically process and index the new content

### Customization

- **Chunk Size**: Modify `max_tokens` in `ingest.py` (default: 800)
- **Retrieval Count**: Change `top_k` in `app.py` (default: 5)
- **Embedding Model**: Update `embedding_model` in both files
- **LLM Model**: Change `model` in `app.py`

## Troubleshooting

### Common Issues

1. **"No documents found"**: Run the ingestion endpoint first
2. **Embedding errors**: Check your Google API key and quota
3. **ChromaDB errors**: Ensure write permissions for the `chroma_db/` directory

### Logs

Check the console output for detailed error messages and processing status.

## License

This project is for educational and development purposes.
