import type React from 'react';

export function categoryButtonStyle(active: boolean): React.CSSProperties {
  return {
    border: `1px solid ${active ? '#0f172a' : '#cbd5e1'}`,
    borderRadius: '10px',
    padding: '8px 16px',
    cursor: 'pointer',
    fontWeight: active ? 600 : 500,
    backgroundColor: active ? '#0f172a' : '#fff',
    color: active ? '#fff' : '#334155',
  };
}

export function tagButtonStyle(active: boolean): React.CSSProperties {
  return {
    border: `1px solid ${active ? '#2563eb' : '#cbd5e1'}`,
    borderRadius: '999px',
    padding: '6px 12px',
    cursor: 'pointer',
    backgroundColor: active ? '#2563eb' : '#fff',
    color: active ? '#fff' : '#334155',
  };
}
