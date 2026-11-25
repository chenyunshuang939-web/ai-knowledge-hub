import type React from 'react';

export function categoryButtonStyle(active: boolean): React.CSSProperties {
  return {
    fontWeight: active ? 600 : 500,
  };
}

export function tagButtonStyle(active: boolean): React.CSSProperties {
  return {
    fontWeight: active ? 600 : 500,
  };
}
