"""
Kubernetes Copilot Backend

FastAPI server that provides a chat interface for Kubernetes documentation
using retrieval-augmented generation with Gemini API and ChromaDB.
"""

import os
import json
import requests
from typing import List, Dict, Any, Optional
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import chromadb
from chromadb.config import Settings
import google.generativeai as genai
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="Kubernetes Copilot API",
    description="AI-powered Kubernetes documentation assistant",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class ChatRequest(BaseModel):
    question: str

class ChatResponse(BaseModel):
    answer: str
    sources: List[Dict[str, str]]

class IngestResponse(BaseModel):
    message: str
    total_chunks: int

class KubernetesCopilot:
    def __init__(self, persist_dir: str = "./chroma_db"):
        """Initialize the Kubernetes Copilot with ChromaDB and OpenRouter API."""
        self.persist_dir = persist_dir
        
        # Initialize APIs
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        self.google_api_key = os.getenv("GOOGLE_API_KEY")
        
        if not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable is required")
        
        # Initialize Google Generative AI for embeddings
        if self.google_api_key:
            genai.configure(api_key=self.google_api_key)
            self.embedding_model = "models/text-embedding-004"
        else:
            self.embedding_model = None
        
        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )
        
        try:
            self.collection = self.chroma_client.get_collection("kubernetes_docs")
        except Exception:
            self.collection = None
    
    def get_embedding(self, text: str) -> List[float]:
        """Get embedding for text using Google's text-embedding-004 model."""
        try:
            result = genai.embed_content(
                model=self.embedding_model,
                content=text,
                task_type="retrieval_query"
            )
            return result['embedding']
        except Exception as e:
            print(f"Error getting embedding: {e}")
            return []
    
    def retrieve_relevant_docs(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve relevant documents from ChromaDB."""
        if not self.collection:
            return []
        
        try:
            # Get embedding for query
            query_embedding = self.get_embedding(query)
            if not query_embedding:
                return []
            
            # Query ChromaDB
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances"]
            )
            
            # Format results
            docs = []
            for i, (doc, metadata, distance) in enumerate(zip(
                results['documents'][0],
                results['metadatas'][0],
                results['distances'][0]
            )):
                docs.append({
                    "content": doc,
                    "metadata": metadata,
                    "similarity_score": 1 - distance  # Convert distance to similarity
                })
            
            return docs
        except Exception as e:
            print(f"Error retrieving documents: {e}")
            return []
    
    def build_prompt(self, query: str, context_docs: List[Dict[str, Any]]) -> str:
        """Build the prompt for Gemini with context and rules."""
        if not context_docs:
            return f"""You are a Kubernetes Copilot assistant.

User Question: {query}

I couldn't find relevant information in the Kubernetes documentation for this question. Please let the user know that you couldn't find this information in the official Kubernetes docs and suggest they check the official documentation or try rephrasing their question.

Rules:
- Always be helpful and professional
- If you don't have access to the specific information, clearly state this
- Suggest alternative ways to find the information
- Never hallucinate or make up API fields or configurations"""

        # Build context from retrieved documents
        context_parts = []
        sources = []
        
        for i, doc in enumerate(context_docs, 1):
            content = doc["content"]
            metadata = doc["metadata"]
            
            context_parts.append(f"Document {i}:\n{content}\n")
            
            # Extract source information
            source = {
                "title": metadata.get("title", "Unknown"),
                "url": metadata.get("url", ""),
                "section": metadata.get("section", "General")
            }
            sources.append(source)
        
        context = "\n".join(context_parts)
        
        prompt = f"""You are a Kubernetes expert. Answer this question with clear, well-formatted markdown. DO NOT wrap your entire response in code blocks. Return clean markdown that can be rendered directly.

**Question:** {query}

**Context from Kubernetes Documentation:**
{context}

**Formatting Requirements:**
- Start with a clear theoretical explanation paragraph before showing any code
- Explain the concept, purpose, and key principles first
- Then provide practical examples and code snippets
- Use bullet points (•) for lists and explanations
- Include YAML code examples in ```yaml blocks with proper syntax highlighting
- Use **bold** for important terms and concepts
- Use ## for section headings
- Use numbered lists for step-by-step instructions
- For comparisons and differences, use clean markdown tables with proper alignment
- Table format: | Feature | Option A | Option B | with clear headers and aligned columns
- Format sources as bullet points with clickable links
- Make explanations clear and concise
- Provide practical examples when possible
- DO NOT wrap the entire response in ```markdown or ``` code blocks

**Answer:**"""
        
        return prompt
    
    def call_openrouter_api(self, prompt: str) -> str:
        """Call the OpenRouter API with DeepSeek R1 to generate a response."""
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Kubernetes Copilot"
        }
        
        data = {
            "model": "deepseek/deepseek-r1",
            "messages": [
                {
                    "role": "system",
                    "content": "You are a Kubernetes expert assistant. Always start with clear theoretical explanations before showing code examples. Explain concepts, purposes, and principles first, then provide practical examples. Use proper markdown formatting, bullet points, YAML code examples, and detailed explanations. For comparisons and differences, use clean markdown tables with proper alignment (| Feature | Option A | Option B |). DO NOT wrap your entire response in code blocks - return clean markdown that can be rendered directly. Format sources as bullet points with clickable links."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": 2000,
            "temperature": 0.7
        }
        
        try:
            response = requests.post(url, headers=headers, json=data, timeout=15)
            print(f"OpenRouter API response status: {response.status_code}")
            if response.status_code != 200:
                print(f"OpenRouter API error response: {response.text}")
            response.raise_for_status()
            result = response.json()
            return result["choices"][0]["message"]["content"]
        except Exception as e:
            print(f"Error calling OpenRouter API: {e}")
            raise e

    def generate_response(self, query: str) -> Dict[str, Any]:
        """Generate response using retrieval-augmented generation."""
        # Retrieve relevant documents
        context_docs = self.retrieve_relevant_docs(query, top_k=5)
        
        if not context_docs:
            return {
                "answer": "I couldn't find this information in the Kubernetes documentation. Please check the official Kubernetes docs or try rephrasing your question.",
                "sources": []
            }
        
        # Extract sources from context docs
        sources = []
        for doc in context_docs:
            metadata = doc["metadata"]
            # Clean up section names
            section = metadata.get("section", "General")
            clean_section = section.replace("{{%", "").replace("%}}", "").replace("{{", "").replace("}}", "").replace("heading", "").replace('"', "").strip()
            if clean_section.startswith("objectives"):
                clean_section = "Overview"
            elif clean_section.startswith("prerequisites"):
                clean_section = "Prerequisites"
            
            sources.append({
                "title": metadata.get("title", "Unknown"),
                "url": metadata.get("url", ""),
                "section": clean_section
            })
        
        # Build prompt
        prompt = self.build_prompt(query, context_docs)
        
        try:
            # Generate response with OpenRouter DeepSeek R1 (primary) or Gemini (fallback)
            if self.openrouter_api_key:
                answer = self.call_openrouter_api(prompt)
            elif self.google_api_key and self.embedding_model:
                # Fallback to Gemini if available
                genai.configure(api_key=self.google_api_key)
                model = genai.GenerativeModel("gemini-1.5-pro")
                response = model.generate_content(prompt)
                answer = response.text
            else:
                raise Exception("No API keys available")
            
            return {
                "answer": answer,
                "sources": sources
            }
            
        except Exception as e:
            error_msg = str(e)
            print(f"Error generating response: {e}")
            
            # Check if it's a quota error
            if "429" in error_msg or "quota" in error_msg.lower():
                # Provide a helpful fallback response with retrieved content
                fallback_answer = self._create_fallback_response(query, context_docs)
                return {
                    "answer": fallback_answer,
                    "sources": sources
                }
            else:
                return {
                    "answer": "I encountered an error while processing your question. Please try again.",
                    "sources": sources
                }
    
    def _create_fallback_response(self, query: str, context_docs: List[Dict[str, Any]]) -> str:
        """Create a well-formatted fallback response with YAML examples."""
        import re
        
        response = f"## {query}\n\n"
        
        # Extract YAML examples and content from context docs
        yaml_examples = []
        bash_examples = []
        explanations = []
        
        for doc in context_docs[:3]:
            content = doc["content"]
            metadata = doc["metadata"]
            
            # Look for YAML code blocks
            yaml_blocks = re.findall(r'```yaml\n(.*?)\n```', content, re.DOTALL)
            if yaml_blocks:
                yaml_examples.extend(yaml_blocks)
            
            # Look for bash/shell code blocks
            bash_blocks = re.findall(r'```bash\n(.*?)\n```', content, re.DOTALL)
            if bash_blocks:
                bash_examples.extend(bash_blocks)
            
            # Extract explanations
            clean_content = content.replace("{{%", "").replace("%}}", "").replace("{{", "").replace("}}", "")
            # Clean up section names
            section = metadata.get("section", "General")
            clean_section = section.replace("{{%", "").replace("%}}", "").replace("{{", "").replace("}}", "").replace("heading", "").replace('"', "").strip()
            if clean_section.startswith("objectives"):
                clean_section = "Overview"
            elif clean_section.startswith("prerequisites"):
                clean_section = "Prerequisites"
            
            explanations.append({
                "title": metadata.get("title", "Unknown"),
                "url": metadata.get("url", ""),
                "section": clean_section,
                "content": clean_content[:300] + "..." if len(clean_content) > 300 else clean_content
            })
        
        # Add detailed explanation
        response += "### 📖 Detailed Explanation\n\n"
        response += "Based on the Kubernetes documentation, here's what you need to know:\n\n"
        
        # Add bullet points for key concepts based on query type
        if "pod" in query.lower():
            response += "• **Key Concepts about Pods:**\n"
            response += "  - Pods are the smallest deployable units in Kubernetes\n"
            response += "  - They contain one or more containers with shared resources\n"
            response += "  - Pods are managed by higher-level controllers like Deployments\n"
            response += "  - Each pod gets a unique IP address and shared storage\n\n"
        elif "deployment" in query.lower():
            response += "• **Key Concepts about Deployments:**\n"
            response += "  - Deployments manage replica sets and pods\n"
            response += "  - They provide declarative updates and rollbacks\n"
            response += "  - Deployments ensure desired state is maintained\n"
            response += "  - They handle scaling and updates automatically\n\n"
        elif "service" in query.lower():
            response += "• **Key Concepts about Services:**\n"
            response += "  - Services provide stable network access to pods\n"
            response += "  - They abstract pod IP addresses and ports\n"
            response += "  - Services enable load balancing across pods\n"
            response += "  - They provide service discovery within the cluster\n\n"
        else:
            response += "• **Key Concepts:**\n"
            response += "  - Kubernetes manages containerized applications\n"
            response += "  - It provides declarative configuration and automation\n"
            response += "  - Resources are defined using YAML manifests\n"
            response += "  - kubectl is the command-line interface\n\n"
        
        # Add YAML examples if found
        if yaml_examples:
            response += "### 💻 YAML Examples\n\n"
            for i, yaml_example in enumerate(yaml_examples[:2], 1):
                response += f"**Example {i}:**\n\n"
                response += f"```yaml\n{yaml_example.strip()}\n```\n\n"
        else:
            # Provide default YAML examples based on query type
            if "pod" in query.lower():
                response += "### 💻 YAML Examples\n\n"
                response += "**Basic Pod Example:**\n\n"
                response += "```yaml\n"
                response += "apiVersion: v1\n"
                response += "kind: Pod\n"
                response += "metadata:\n"
                response += "  name: my-pod\n"
                response += "  labels:\n"
                response += "    app: my-app\n"
                response += "spec:\n"
                response += "  containers:\n"
                response += "  - name: my-container\n"
                response += "    image: nginx:1.14.2\n"
                response += "    ports:\n"
                response += "    - containerPort: 80\n"
                response += "```\n\n"
            elif "deployment" in query.lower():
                response += "### 💻 YAML Examples\n\n"
                response += "**Basic Deployment Example:**\n\n"
                response += "```yaml\n"
                response += "apiVersion: apps/v1\n"
                response += "kind: Deployment\n"
                response += "metadata:\n"
                response += "  name: nginx-deployment\n"
                response += "spec:\n"
                response += "  replicas: 3\n"
                response += "  selector:\n"
                response += "    matchLabels:\n"
                response += "      app: nginx\n"
                response += "  template:\n"
                response += "    metadata:\n"
                response += "      labels:\n"
                response += "        app: nginx\n"
                response += "    spec:\n"
                response += "      containers:\n"
                response += "      - name: nginx\n"
                response += "        image: nginx:1.14.2\n"
                response += "        ports:\n"
                response += "        - containerPort: 80\n"
                response += "```\n\n"
        
        # Add step-by-step instructions
        response += "### 🚀 Step-by-Step Instructions\n\n"
        if "pod" in query.lower():
            response += "1. **Create a YAML file** with your pod configuration\n"
            response += "2. **Apply the configuration** using `kubectl apply -f <filename>`\n"
            response += "3. **Verify the pod** with `kubectl get pods`\n"
            response += "4. **Check pod details** with `kubectl describe pod <pod-name>`\n\n"
        elif "deployment" in query.lower():
            response += "1. **Create a YAML file** with your deployment configuration\n"
            response += "2. **Apply the deployment** using `kubectl apply -f <filename>`\n"
            response += "3. **Check deployment status** with `kubectl get deployments`\n"
            response += "4. **View pods** with `kubectl get pods`\n\n"
        else:
            response += "1. **Create a YAML file** with your resource configuration\n"
            response += "2. **Apply the configuration** using `kubectl apply -f <filename>`\n"
            response += "3. **Verify the resource** with `kubectl get <resource-type>`\n"
            response += "4. **Check details** with `kubectl describe <resource-type> <name>`\n\n"
        
        # Add common commands
        response += "### 🔧 Common Commands\n\n"
        response += "```bash\n"
        if "pod" in query.lower():
            response += "# List all pods\n"
            response += "kubectl get pods\n\n"
            response += "# Describe a specific pod\n"
            response += "kubectl describe pod <pod-name>\n\n"
            response += "# View pod logs\n"
            response += "kubectl logs <pod-name>\n\n"
            response += "# Execute command in pod\n"
            response += "kubectl exec -it <pod-name> -- /bin/bash\n"
        elif "deployment" in query.lower():
            response += "# List deployments\n"
            response += "kubectl get deployments\n\n"
            response += "# Describe deployment\n"
            response += "kubectl describe deployment <deployment-name>\n\n"
            response += "# Scale deployment\n"
            response += "kubectl scale deployment <deployment-name> --replicas=5\n\n"
            response += "# Update deployment\n"
            response += "kubectl set image deployment/<deployment-name> nginx=nginx:1.16\n"
        else:
            response += "# List resources\n"
            response += "kubectl get <resource-type>\n\n"
            response += "# Describe resource\n"
            response += "kubectl describe <resource-type> <name>\n\n"
            response += "# Apply configuration\n"
            response += "kubectl apply -f <filename>\n\n"
            response += "# Delete resource\n"
            response += "kubectl delete <resource-type> <name>\n"
        response += "```\n\n"
        
        # Add sources
        response += "### 📚 Sources\n\n"
        for i, explanation in enumerate(explanations[:3], 1):
            response += f"• [{explanation['title']}]({explanation['url']}) - {explanation['section']}\n"
        
        response += "\n> **Note:** This response is generated from official Kubernetes documentation. "
        response += "For the most up-to-date information, always refer to the official docs."
        
        return response

# Initialize the copilot
copilot = KubernetesCopilot()

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Kubernetes Copilot API",
        "version": "1.0.0",
        "endpoints": {
            "POST /ingest": "Run the ingestion pipeline",
            "POST /chat": "Chat with the Kubernetes assistant"
        }
    }

@app.post("/ingest", response_model=IngestResponse)
async def ingest_docs(background_tasks: BackgroundTasks):
    """Run the document ingestion pipeline."""
    try:
        # Import and run the ingestion script
        from ingest import KubernetesDocIngester
        
        def run_ingestion():
            ingester = KubernetesDocIngester()
            return ingester.ingest_documents()
        
        # Run ingestion in background
        total_chunks = run_ingestion()
        
        return IngestResponse(
            message="Document ingestion completed successfully",
            total_chunks=total_chunks
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Chat endpoint for asking questions about Kubernetes."""
    try:
        if not copilot.collection:
            raise HTTPException(
                status_code=400, 
                detail="No documents found. Please run /ingest first to load Kubernetes documentation."
            )
        
        # Generate response
        result = copilot.generate_response(request.question)
        
        return ChatResponse(
            answer=result["answer"],
            sources=result["sources"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    collection_status = "connected" if copilot.collection else "not_connected"
    return {
        "status": "healthy",
        "collection_status": collection_status,
        "total_documents": copilot.collection.count() if copilot.collection else 0
    }

@app.post("/search")
async def search_docs(request: ChatRequest):
    """Search endpoint that returns relevant documents without AI generation."""
    try:
        if not copilot.collection:
            raise HTTPException(
                status_code=400, 
                detail="No documents found. Please run /ingest first to load Kubernetes documentation."
            )
        
        # Retrieve relevant documents
        context_docs = copilot.retrieve_relevant_docs(request.question, top_k=5)
        
        if not context_docs:
            return {
                "query": request.question,
                "results": [],
                "message": "No relevant documents found for this query."
            }
        
        # Format results
        results = []
        for doc in context_docs:
            metadata = doc["metadata"]
            results.append({
                "title": metadata.get("title", "Unknown"),
                "section": metadata.get("section", "General"),
                "url": metadata.get("url", ""),
                "content": doc["content"],
                "similarity_score": doc["similarity_score"]
            })
        
        return {
            "query": request.question,
            "results": results,
            "total_found": len(results)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
