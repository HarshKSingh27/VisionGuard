export function CardSkeleton({ count = 4 }) {
  return (
    <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="animate-pulse rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm"
        >
          <div className="flex items-start justify-between">
            <div className="space-y-3">
              <div className="h-4 w-28 rounded bg-slate-200" />
              <div className="h-8 w-20 rounded bg-slate-200" />
              <div className="h-3 w-24 rounded bg-slate-100" />
            </div>
            <div className="h-12 w-12 rounded-xl bg-slate-200" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 5, columns = 5 }) {
  return (
    <div className="animate-pulse overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm">
      <div className="border-b border-slate-100 bg-slate-50/70 px-6 py-4">
        <div className="h-4 w-40 rounded bg-slate-200" />
      </div>
      <div className="divide-y divide-slate-100 p-6">
        {Array.from({ length: rows }).map((_, rowIdx) => (
          <div key={rowIdx} className="flex items-center gap-4 py-3.5 first:pt-0 last:pb-0">
            {Array.from({ length: columns }).map((__, colIdx) => (
              <div
                key={colIdx}
                className={`h-4 rounded bg-slate-200 ${
                  colIdx === 0 ? 'w-1/4' : 'flex-1'
                }`}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function ChartSkeleton({ height = 'h-72' }) {
  return (
    <div className="animate-pulse rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
      <div className="mb-6 flex items-center justify-between">
        <div className="space-y-2">
          <div className="h-5 w-44 rounded bg-slate-200" />
          <div className="h-3 w-60 rounded bg-slate-100" />
        </div>
        <div className="h-8 w-24 rounded-lg bg-slate-100" />
      </div>
      <div className={`flex items-end gap-3 ${height} pt-4`}>
        {[45, 72, 58, 90, 64, 80, 52, 68].map((pct, idx) => (
          <div
            key={idx}
            className="flex-1 rounded-t-md bg-slate-200"
            style={{ height: `${pct}%` }}
          />
        ))}
      </div>
    </div>
  );
}

export default function LoadingSkeleton({
  variant = 'card',
  count = 4,
  rows = 5,
  columns = 5,
  className = '',
}) {
  if (variant === 'table') {
    return (
      <div className={className}>
        <TableSkeleton rows={rows} columns={columns} />
      </div>
    );
  }

  if (variant === 'chart') {
    return (
      <div className={className}>
        <ChartSkeleton />
      </div>
    );
  }

  if (variant === 'text') {
    return (
      <div className={`animate-pulse space-y-3 ${className}`}>
        {Array.from({ length: rows }).map((_, idx) => (
          <div
            key={idx}
            className="h-4 rounded bg-slate-200"
            style={{ width: `${Math.max(45, 95 - idx * 12)}%` }}
          />
        ))}
      </div>
    );
  }

  return (
    <div className={className}>
      <CardSkeleton count={count} />
    </div>
  );
}
