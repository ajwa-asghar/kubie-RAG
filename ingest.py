"""
Kubernetes Documentation Ingestion Script

This script processes Kubernetes Markdown documentation files,
splits them into chunks, extracts code blocks, and stores them
in ChromaDB with embeddings using Google's text-embedding-004 model.
"""

import os
import re
import json
import tiktoken
from pathlib import Path
from typing import List, Dict, Any, Tuple
import chromadb
from chromadb.config import Settings
import google.generativeai as genai
from dotenv import load_dotenv
import markdown
from bs4 import BeautifulSoup

# Load environment variables
load_dotenv()

class KubernetesDocIngester:
    def __init__(self, docs_dir: str = "docs", persist_dir: str = "./chroma_db"):
        """Initialize the ingester with paths and models."""
        self.docs_dir = Path(docs_dir)
        self.persist_dir = persist_dir
        
        # Initialize Google Generative AI
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable is required")
        
        genai.configure(api_key=api_key)
        self.embedding_model = "models/text-embedding-004"
        
        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Get or create collection
        self.collection = self.chroma_client.get_or_create_collection(
            name="kubernetes_docs",
            metadata={"description": "Kubernetes documentation chunks with embeddings"}
        )
        
        # Initialize tokenizer for chunking
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
        
    def extract_code_blocks(self, content: str) -> List[Dict[str, str]]:
        """Extract YAML and code blocks from markdown content."""
        code_blocks = []
        
        # Pattern to match code blocks with optional language specification
        code_pattern = r'```(\w+)?\n(.*?)\n```'
        matches = re.findall(code_pattern, content, re.DOTALL)
        
        for lang, code in matches:
            if lang and lang.lower() in ['yaml', 'yml', 'json', 'bash', 'sh', 'shell']:
                code_blocks.append({
                    "language": lang,
                    "content": code.strip(),
                    "type": "yaml" if lang.lower() in ['yaml', 'yml'] else "code"
                })
        
        return code_blocks
    
    def extract_metadata(self, file_path: Path, content: str) -> Dict[str, str]:
        """Extract metadata from markdown file."""
        # Extract title from first H1 or filename
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        title = title_match.group(1) if title_match else file_path.stem
        
        # Extract section from H2 headers
        section_match = re.search(r'^##\s+(.+)$', content, re.MULTILINE)
        section = section_match.group(1) if section_match else "General"
        
        # Create URL-like identifier
        url = f"https://kubernetes.io/docs/{file_path.stem}"
        
        return {
            "title": title,
            "url": url,
            "section": section,
            "file_path": str(file_path)
        }
    
    def chunk_text(self, text: str, max_tokens: int = 800, overlap: int = 100) -> List[str]:
        """Split text into chunks with token-based sizing and overlap."""
        tokens = self.tokenizer.encode(text)
        chunks = []
        
        start = 0
        while start < len(tokens):
            end = min(start + max_tokens, len(tokens))
            chunk_tokens = tokens[start:end]
            chunk_text = self.tokenizer.decode(chunk_tokens)
            chunks.append(chunk_text)
            
            if end == len(tokens):
                break
                
            start = end - overlap
        
        return chunks
    
    def process_markdown_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Process a single markdown file and return chunks with metadata."""
        print(f"Processing: {file_path}")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            return []
        
        # Convert markdown to HTML then extract text
        html = markdown.markdown(content)
        soup = BeautifulSoup(html, 'html.parser')
        text_content = soup.get_text()
        
        # Extract code blocks
        code_blocks = self.extract_code_blocks(content)
        
        # Extract metadata
        metadata = self.extract_metadata(file_path, content)
        
        # Chunk the text
        chunks = self.chunk_text(text_content)
        
        # Create documents with metadata
        documents = []
        for i, chunk in enumerate(chunks):
            doc = {
                "content": chunk,
                "metadata": {
                    **metadata,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "code_blocks": json.dumps(code_blocks) if code_blocks else "[]"
                }
            }
            documents.append(doc)
        
        return documents
    
    def get_embedding(self, text: str) -> List[float]:
        """Get embedding for text using Google's text-embedding-004 model."""
        try:
            result = genai.embed_content(
                model=self.embedding_model,
                content=text,
                task_type="retrieval_document"
            )
            return result['embedding']
        except Exception as e:
            print(f"Error getting embedding: {e}")
            return []
    
    def ingest_documents(self) -> int:
        """Process all markdown files in the docs directory."""
        if not self.docs_dir.exists():
            print(f"Docs directory {self.docs_dir} does not exist")
            return 0
        
        markdown_files = list(self.docs_dir.rglob("*.md"))
        if not markdown_files:
            print(f"No markdown files found in {self.docs_dir}")
            return 0
        
        total_documents = 0
        
        for file_path in markdown_files:
            documents = self.process_markdown_file(file_path)
            
            for doc in documents:
                # Get embedding
                embedding = self.get_embedding(doc["content"])
                if not embedding:
                    continue
                
                # Generate unique ID
                doc_id = f"{doc['metadata']['file_path']}_{doc['metadata']['chunk_index']}"
                
                # Add to ChromaDB
                try:
                    self.collection.add(
                        ids=[doc_id],
                        embeddings=[embedding],
                        documents=[doc["content"]],
                        metadatas=[doc["metadata"]]
                    )
                    total_documents += 1
                except Exception as e:
                    print(f"Error adding document to ChromaDB: {e}")
        
        print(f"Successfully ingested {total_documents} document chunks")
        return total_documents
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection."""
        count = self.collection.count()
        return {
            "total_chunks": count,
            "collection_name": self.collection.name
        }

def main():
    """Main function to run the ingestion process."""
    print("Starting Kubernetes documentation ingestion...")
    
    # Initialize ingester
    ingester = KubernetesDocIngester()
    
    # Run ingestion
    total_docs = ingester.ingest_documents()
    
    # Print statistics
    stats = ingester.get_collection_stats()
    print(f"\nIngestion complete!")
    print(f"Total chunks processed: {total_docs}")
    print(f"Collection stats: {stats}")

if __name__ == "__main__":
    main()
