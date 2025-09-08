import React, { useState, useRef, useEffect } from 'react';
import { Send, Copy, Check } from 'lucide-react';

// Types
interface Message {
  id: string;
  content: string;
  isUser: boolean;
  timestamp: Date;
  hasCode?: boolean;
  sources?: Source[];
}

interface Source {
  title: string;
  url: string;
  section: string;
}

interface CodeBlock {
  language: string;
  code: string;
  explanation?: string;
}

// API Configuration
const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

// Custom Hook for Chat Management
const useChat = () => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [input, setInput] = useState('');

  const addMessage = (content: string, isUser: boolean, hasCode = false, sources?: Source[]) => {
    const newMessage: Message = {
      id: Date.now().toString(),
      content,
      isUser,
      timestamp: new Date(),
      hasCode,
      sources
    };
    setMessages(prev => [...prev, newMessage]);
  };

  const sendMessage = async (message: string) => {
    if (!message.trim() || isLoading) return;

    // Add user message
    addMessage(message, true);
    setInput('');
    setIsLoading(true);

    try {
      const response = await fetchFromRAG(message);
      addMessage(response.content, false, response.hasCode, response.sources);
    } catch (error) {
      console.error('Error sending message:', error);
      addMessage('Sorry, I encountered an error. Please try again.', false);
    } finally {
      setIsLoading(false);
    }
  };

  return {
    messages,
    isLoading,
    input,
    setInput,
    sendMessage,
    addMessage
  };
};

// API function to call our Kubernetes Copilot backend
const fetchFromRAG = async (query: string): Promise<{ content: string; hasCode: boolean; sources?: Source[] }> => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ question: query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    
    // Check if response has sources
    const sources = data.sources || [];
    
    // Determine if content has code blocks
    const hasCode = /```[\s\S]*?```/.test(data.answer) || /`[^`]+`/.test(data.answer);
    
    // Format the response with sources if available
    let formattedContent = data.answer;
    
    if (sources.length > 0) {
      formattedContent += '\n\n**Sources:**\n';
      sources.forEach((source: Source, index: number) => {
        formattedContent += `${index + 1}. [${source.title}](${source.url}) (${source.section})\n`;
      });
    }

    return {
      content: formattedContent,
      hasCode,
      sources
    };
  } catch (error) {
    console.error('API call failed:', error);
    
    // Fallback: try search endpoint if chat fails
    try {
      const searchResponse = await fetch(`${API_BASE_URL}/search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ question: query }),
      });

      if (searchResponse.ok) {
        const searchData = await searchResponse.json();
        
        if (searchData.results && searchData.results.length > 0) {
          let content = `I found relevant information about "${query}" in the Kubernetes documentation:\n\n`;
          
          searchData.results.slice(0, 3).forEach((result: any, index: number) => {
            content += `**${index + 1}. ${result.title}** (${result.section})\n`;
            content += `${result.content.substring(0, 200)}...\n\n`;
          });
          
          content += `*Note: This is a search result. For a complete AI-generated response, please check the API status.*`;
          
          return {
            content,
            hasCode: false,
            sources: searchData.results.map((r: any) => ({
              title: r.title,
              url: r.url,
              section: r.section
            }))
          };
        }
      }
    } catch (searchError) {
      console.error('Search fallback also failed:', searchError);
    }
    
    throw new Error('Unable to connect to the Kubernetes Copilot backend. Please check if the server is running.');
  }
};

// Code Block Component
const CodeBlock: React.FC<{ children: string; language: string; explanation?: string }> = ({ 
  children, 
  language, 
  explanation 
}) => {
  const [copied, setCopied] = useState(false);

  const copyToClipboard = async () => {
    try {
      await navigator.clipboard.writeText(children);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy code:', err);
    }
  };

  return (
    <div className="code-block">
      <div className="code-header">
        <span className="code-language">{language}</span>
        <button 
          onClick={copyToClipboard}
          className="copy-button"
          aria-label="Copy code"
        >
          {copied ? <Check size={16} /> : <Copy size={16} />}
          {copied ? 'Copied!' : 'Copy'}
        </button>
      </div>
      <div className="code-content">
        <pre>
          <code className={`language-${language}`}>
            {explanation && `# ${explanation}\n`}
            {children}
          </code>
        </pre>
      </div>
    </div>
  );
};

// Message Component
const MessageBubble: React.FC<{ message: Message }> = ({ message }) => {
  const parseContent = (content: string) => {
    const parts = [];
    const codeBlockRegex = /```(\w+)?\n([\s\S]*?)```/g;
    const inlineCodeRegex = /`([^`]+)`/g;
    const boldRegex = /\*\*(.*?)\*\*/g;
    const headingRegex = /^(#{1,6})\s+(.+)$/gm;
    const blockquoteRegex = /^>\s+(.+)$/gm;
    const hrRegex = /^---$/gm;
    
    let lastIndex = 0;
    let match;

    // Handle code blocks
    while ((match = codeBlockRegex.exec(content)) !== null) {
      // Add text before code block
      if (match.index > lastIndex) {
        const textContent = content.slice(lastIndex, match.index);
        parts.push(
          <div key={`text-${lastIndex}`} 
               dangerouslySetInnerHTML={{ 
                 __html: textContent
                   .replace(inlineCodeRegex, '<code class="inline-code">$1</code>')
                   .replace(boldRegex, '<strong>$1</strong>')
                   .replace(headingRegex, (match, hashes, text) => {
                     const level = hashes.length;
                     return `<h${level}>${text}</h${level}>`;
                   })
                   .replace(blockquoteRegex, '<blockquote>$1</blockquote>')
                   .replace(hrRegex, '<hr>')
                   .replace(/\n/g, '<br/>')
               }} 
          />
        );
      }

      // Add code block
      const language = match[1] || 'text';
      const code = match[2].trim();
      parts.push(
        <CodeBlock key={`code-${match.index}`} language={language}>
          {code}
        </CodeBlock>
      );

      lastIndex = match.index + match[0].length;
    }

    // Add remaining text
    if (lastIndex < content.length) {
      const textContent = content.slice(lastIndex);
      parts.push(
        <div key={`text-${lastIndex}`}
             dangerouslySetInnerHTML={{ 
               __html: textContent
                 .replace(inlineCodeRegex, '<code class="inline-code">$1</code>')
                 .replace(boldRegex, '<strong>$1</strong>')
                 .replace(headingRegex, (match, hashes, text) => {
                   const level = hashes.length;
                   return `<h${level}>${text}</h${level}>`;
                 })
                 .replace(blockquoteRegex, '<blockquote>$1</blockquote>')
                 .replace(hrRegex, '<hr>')
                 .replace(/\n/g, '<br/>')
             }} 
        />
      );
    }

    return parts.length > 0 ? parts : [<div key="content">{content}</div>];
  };

  return (
    <div className={`message ${message.isUser ? 'user' : 'assistant'}`}>
      <div className="message-content">
        <div className="message-bubble">
          {message.hasCode ? parseContent(message.content) : message.content}
        </div>
        {message.sources && message.sources.length > 0 && (
          <div className="sources">
            <div className="sources-title">📚 Sources:</div>
            {message.sources.map((source, index) => (
              <a 
                key={index} 
                href={source.url} 
                target="_blank" 
                rel="noopener noreferrer"
                className="source-link"
              >
                {index + 1}. {source.title} ({source.section})
              </a>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

// Typing Indicator Component
const TypingIndicator: React.FC = () => (
  <div className="typing-indicator">
    <span>Kubie is thinking...</span>
    <div className="typing-dots">
      <div className="typing-dot" />
      <div className="typing-dot" />
      <div className="typing-dot" />
    </div>
  </div>
);

// Suggestion Chips Component
const SuggestionChips: React.FC<{ onSelect: (suggestion: string) => void }> = ({ onSelect }) => {
  const suggestions = [
    'What is a pod in Kubernetes?',
    'How do I create a deployment?',
    'Show me a service example',
    'What are resource limits and requests?',
    'How do I configure a ConfigMap?',
    'Troubleshoot pod issues',
    'How to scale deployments?',
    'Explain Kubernetes networking'
  ];

  return (
    <div className="quick-suggestions">
      {suggestions.map((suggestion, index) => (
        <button
          key={index}
          className="suggestion-chip"
          onClick={() => onSelect(suggestion)}
        >
          {suggestion}
        </button>
      ))}
    </div>
  );
};

// Main Chat Component
const KubieChat: React.FC = () => {
  const { messages, isLoading, input, setInput, sendMessage } = useChat();
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 120)}px`;
    }
  }, [input]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage(input);
    }
  };

  return (
    <div className="app-container">
      {/* Header */}
      <header className="header">
        <h1 className="brand-title">kubie</h1>
        <p className="brand-subtitle">Your intelligent Kubernetes documentation assistant</p>
      </header>

      {/* Chat Interface */}
      <div className="chat-interface">
        <div className="messages-container">
          {messages.length === 0 ? (
            <div className="empty-state">
              <div className="empty-state-icon">🚀</div>
              <h3>Ready to explore Kubernetes!</h3>
              <p>
                Ask me about deployments, services, pods, configurations, or any K8s concept. 
                I'll provide detailed explanations with YAML examples and kubectl commands.
              </p>
              <SuggestionChips onSelect={sendMessage} />
            </div>
          ) : (
            <>
              {messages.map((message) => (
                <MessageBubble key={message.id} message={message} />
              ))}
              {isLoading && <TypingIndicator />}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>
      </div>

      {/* Input Section */}
      <form onSubmit={handleSubmit} className="input-section">
        <div className="input-wrapper">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask about Kubernetes deployments, services, pods, troubleshooting..."
            className="input-field"
            rows={1}
            disabled={isLoading}
          />
          <button
            type="submit"
            className="send-button"
            disabled={isLoading || !input.trim()}
          >
            <Send size={20} />
          </button>
        </div>
      </form>
    </div>
  );
};

export default KubieChat;
