# Kubie Frontend

A beautiful, modern React frontend for the Kubernetes Copilot backend. This frontend provides an elegant chat interface for interacting with the Kubernetes documentation assistant.

## Features

- **Modern UI/UX**: Clean, professional design with smooth animations
- **Real-time Chat**: Interactive chat interface with typing indicators
- **Code Highlighting**: Automatic syntax highlighting for YAML, bash, and other code blocks
- **Source Citations**: Displays sources from official Kubernetes documentation
- **Responsive Design**: Works perfectly on desktop and mobile devices
- **Smart Fallbacks**: Graceful handling when API quota is exceeded

## Quick Start

### Prerequisites

- Node.js 16+ and npm
- Kubernetes Copilot backend running on `http://localhost:8000`

### Installation

```bash
cd frontend
npm install
```

### Development

```bash
npm start
```

The app will open at `http://localhost:3000` and automatically proxy API requests to the backend.

### Production Build

```bash
npm run build
```

## Configuration

### Environment Variables

Create a `.env` file in the frontend directory:

```env
REACT_APP_API_URL=http://localhost:8000
```

### Backend Integration

The frontend automatically integrates with the Kubernetes Copilot backend:

- **Chat Endpoint**: `/chat` - For AI-powered responses
- **Search Endpoint**: `/search` - For fallback when AI quota exceeded
- **Health Check**: `/health` - For system status

## API Integration

The frontend handles two response types:

### 1. AI-Generated Responses (Chat Endpoint)
```json
{
  "answer": "Detailed explanation with code blocks...",
  "sources": [
    {
      "title": "Pod Configuration",
      "url": "https://kubernetes.io/docs/concepts/workloads/pods/",
      "section": "Basic Pod Example"
    }
  ]
}
```

### 2. Search Results (Search Endpoint)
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

## Features in Detail

### Smart Code Handling
- Automatic detection of code blocks in responses
- Syntax highlighting for YAML, bash, JSON, and more
- Copy-to-clipboard functionality with visual feedback
- Inline code styling for better readability

### Source Citations
- Displays sources from official Kubernetes documentation
- Clickable links to original documentation
- Organized by relevance and section

### Error Handling
- Graceful fallback to search when AI quota exceeded
- Clear error messages for connection issues
- Retry mechanisms for failed requests

### Responsive Design
- Mobile-first approach
- Adaptive layouts for all screen sizes
- Touch-friendly interface elements

## Customization

### Styling
All styles are in `src/styles.css`. The design uses:
- CSS custom properties for easy theming
- Modern CSS features (backdrop-filter, gradients)
- Smooth animations and transitions

### Components
- `KubieChat`: Main chat component
- `MessageBubble`: Individual message display
- `CodeBlock`: Code syntax highlighting
- `SuggestionChips`: Quick suggestion buttons

## Development

### Project Structure
```
frontend/
├── public/
│   └── index.html
├── src/
│   ├── App.tsx
│   ├── KubieChat.tsx
│   └── styles.css
├── package.json
└── README.md
```

### Available Scripts
- `npm start`: Start development server
- `npm run build`: Create production build
- `npm test`: Run tests
- `npm run eject`: Eject from Create React App

## Troubleshooting

### Common Issues

1. **Backend Connection Failed**
   - Ensure the Kubernetes Copilot backend is running on port 8000
   - Check the `REACT_APP_API_URL` environment variable

2. **CORS Issues**
   - The backend includes CORS middleware for development
   - For production, configure proper CORS settings

3. **API Quota Exceeded**
   - The frontend automatically falls back to search results
   - Users will see relevant documentation even without AI responses

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is part of the Kubernetes Copilot system.
