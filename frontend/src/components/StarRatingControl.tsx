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
    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: compact ? '12px' : '13px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '6px' }}>
        <span style={{ color: '#334155', fontWeight: 500 }}>
          {item.rating_count > 0 && item.avg_score !== null
            ? `★ ${item.avg_score.toFixed(1)} 分（${item.rating_count} 人评分）`
            : '暂无评分'}
        </span>
        {item.my_score !== null && (
          <span style={{ color: '#2563eb', fontWeight: 500 }}>我的评分：{item.my_score} 分</span>
        )}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexWrap: 'wrap' }}>
        <span style={{ color: '#64748b', marginRight: '4px' }}>
          {item.my_score !== null ? '修改评分：' : '点击评分：'}
        </span>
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
          <button
            type="button"
            disabled={disabled}
            onClick={onClear}
            style={{
              marginLeft: '6px',
              fontSize: '11px',
              color: '#64748b',
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              textDecoration: 'underline',
              padding: 0,
            }}
          >
            撤回
          </button>
        )}
      </div>
    </div>
  );
}
