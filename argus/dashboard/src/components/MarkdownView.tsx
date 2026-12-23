import React from 'react';

function formatInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code key={idx} style={{ background: '#f1f5f9', padding: '0.1rem 0.35rem', borderRadius: '4px', fontSize: '0.85em' }}>
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export function MarkdownView({ content }: { content: string }) {
  const lines = (content || '').split(/\r?\n/);
  const nodes: React.ReactNode[] = [];
  let listItems: string[] = [];

  const flushList = (keyPrefix: number) => {
    if (listItems.length > 0) {
      nodes.push(
        <ul key={`ul-${keyPrefix}`}>
          {listItems.map((item, i) => (
            <li key={i}>{formatInline(item)}</li>
          ))}
        </ul>
      );
      listItems = [];
    }
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(idx);
      return;
    }
    if (line.startsWith('### ')) {
      flushList(idx);
      nodes.push(<h3 key={idx}>{formatInline(line.slice(4))}</h3>);
    } else if (line.startsWith('## ')) {
      flushList(idx);
      nodes.push(<h2 key={idx}>{formatInline(line.slice(3))}</h2>);
    } else if (line.startsWith('# ')) {
      flushList(idx);
      nodes.push(<h1 key={idx}>{formatInline(line.slice(2))}</h1>);
    } else if (line.startsWith('- ') || line.startsWith('* ')) {
      listItems.push(line.slice(2));
    } else {
      flushList(idx);
      nodes.push(<p key={idx}>{formatInline(line)}</p>);
    }
  });
  flushList(lines.length);

  return <div className="markdown-view">{nodes}</div>;
}

