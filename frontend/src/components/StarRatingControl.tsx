import type { ResourceItem } from '../types';

interface StarRatingControlProps {
  item: ResourceItem;
  disabled: boolean;
  onRate: (score: number) => void;
  onClear: () => void;
  compact?: boolean;
}

export function StarRatingControl({
  item,
  disabled,
  onRate,
  onClear,
  compact,
}: StarRatingControlProps) {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '6px',
        fontSize: compact ? '12px' : '13px',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexWrap: 'wrap' }}>
        <span style={{ color: '#64748b', marginRight: '4px' }}>个人推荐度：</span>
        {[1, 2, 3, 4, 5].map((star) => {
          const active = item.my_score !== null && star <= item.my_score;
          return (
            <button
              key={star}
              type="button"
              disabled={disabled}
              aria-label={`评分 ${star} 星`}
              onClick={() => onRate(star)}
              style={{
                border: 'none',
                background: 'none',
                cursor: disabled ? 'not-allowed' : 'pointer',
                padding: '0 2px',
                fontSize: compact ? '16px' : '18px',
                lineHeight: 1,
                color: active ? '#f59e0b' : '#cbd5e1',
              }}
            >
              ★
            </button>
          );
        })}
        {item.my_score !== null && (
          <span style={{ color: '#1e40af', fontWeight: 600, marginLeft: '4px' }}>
            {item.my_score} 星
          </span>
        )}
      </div>
      {item.my_score !== null && (
        <button
          type="button"
          disabled={disabled}
          onClick={onClear}
          style={{
            fontSize: '11px',
            color: '#64748b',
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            textDecoration: 'underline',
            padding: 0,
          }}
        >
          清除
        </button>
      )}
    </div>
  );
}
