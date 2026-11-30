import React, { useEffect, useRef, useState, useCallback } from 'react';
import { ChatMessage } from '../types';
import { Send, Bot, User } from 'lucide-react';

interface ChatInterfaceProps {
  messages: ChatMessage[];
  onSend: (message: string) => Promise<void>;
  loading?: boolean;
  disabled?: boolean;
  placeholder?: string;
}

/** Minimal markdown renderer: handles ```code```, `inline`, **bold**, *italic* */
const renderMarkdown = (text: string): React.ReactNode => {
  const parts: React.ReactNode[] = [];
  // Split by triple backtick code blocks
  const codeBlockRe = /```(\w+)?\n?([\s\S]*?)```/g;
  let last = 0;
  let match;
  let key = 0;

  while ((match = codeBlockRe.exec(text)) !== null) {
    // Text before code block
    if (match.index > last) {
      parts.push(renderInline(text.slice(last, match.index), key++));
    }
    parts.push(
      <pre key={key++}>
        <code>{match[2]}</code>
      </pre>
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) {
    parts.push(renderInline(text.slice(last), key++));
  }
  return <>{parts}</>;
};

const renderInline = (text: string, outerKey: number): React.ReactNode => {
  // Split by newlines, then render bold/italic/inline-code per segment
  const lines = text.split('\n');
  return (
    <React.Fragment key={outerKey}>
      {lines.map((line, li) => {
        const segments = parseInlineMarkup(line);
        return (
          <React.Fragment key={li}>
            {segments}
            {li < lines.length - 1 && <br />}
          </React.Fragment>
        );
      })}
    </React.Fragment>
  );
};

const parseInlineMarkup = (text: string): React.ReactNode[] => {
  const result: React.ReactNode[] = [];
  const re = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*)/g;
  let last = 0;
  let key = 0;
  let m;

  while ((m = re.exec(text)) !== null) {
    if (m.index > last) result.push(text.slice(last, m.index));
    const token = m[0];
    if (token.startsWith('`') && token.endsWith('`')) {
      result.push(<code key={key++}>{token.slice(1, -1)}</code>);
    } else if (token.startsWith('**') && token.endsWith('**')) {
      result.push(<strong key={key++}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith('*') && token.endsWith('*')) {
      result.push(<em key={key++}>{token.slice(1, -1)}</em>);
    }
    last = m.index + token.length;
  }
  if (last < text.length) result.push(text.slice(last));
  return result;
};

export const ChatInterface: React.FC<ChatInterfaceProps> = ({
  messages,
  onSend,
  loading = false,
  disabled = false,
  placeholder = 'Ask a question about the analysis...',
}) => {
  const [input, setInput] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSend = useCallback(async () => {
    const msg = input.trim();
    if (!msg || loading || disabled) return;
    setInput('');
    await onSend(msg);
    inputRef.current?.focus();
  }, [input, loading, disabled, onSend]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="chat-container">
      <div className="chat-messages">
        {messages.map((msg, i) => (
          <div key={i} className={`chat-message ${msg.role}`}>
            <div className={`chat-avatar ${msg.role === 'user' ? 'user-avatar' : ''}`}>
              {msg.role === 'user' ? <User size={16} /> : <Bot size={16} />}
            </div>
            <div className={`chat-bubble ${msg.role}`}>
              {msg.role === 'assistant'
                ? renderMarkdown(msg.content)
                : msg.content}
              {msg.timestamp && (
                <div style={{ marginTop: 6, fontSize: 10, opacity: 0.5, fontFamily: 'var(--font-mono)' }}>
                  {new Date(msg.timestamp).toLocaleTimeString()}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="chat-message assistant">
            <div className="chat-avatar">
              <Bot size={16} />
            </div>
            <div className="chat-bubble assistant">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <div className="typing-indicator">
                  <div className="typing-dot" />
                  <div className="typing-dot" />
                  <div className="typing-dot" />
                </div>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: '#666' }}>
                  DEVFLOW is analyzing...
                </span>
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="chat-input-area">
        <input
          ref={inputRef}
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled || loading}
        />
        <button
          className="btn"
          onClick={handleSend}
          disabled={!input.trim() || loading || disabled}
          style={{ minWidth: 44, padding: '0 16px' }}
        >
          <Send size={16} />
        </button>
      </div>
    </div>
  );
};
