import { isValidElement } from 'react';

const COLOR_MAP = {
  blue: {
    iconBg: 'bg-blue-50 text-blue-600 ring-1 ring-blue-100',
    accent: 'text-blue-600',
  },
  red: {
    iconBg: 'bg-red-50 text-red-600 ring-1 ring-red-100',
    accent: 'text-red-600',
  },
  green: {
    iconBg: 'bg-emerald-50 text-emerald-600 ring-1 ring-emerald-100',
    accent: 'text-emerald-600',
  },
  amber: {
    iconBg: 'bg-amber-50 text-amber-600 ring-1 ring-amber-100',
    accent: 'text-amber-600',
  },
  cyan: {
    iconBg: 'bg-cyan-50 text-cyan-600 ring-1 ring-cyan-100',
    accent: 'text-cyan-600',
  },
};

export default function StatsCard({
  icon: Icon,
  title,
  value,
  color = 'blue',
  subtitle,
}) {
  const palette = COLOR_MAP[color] || COLOR_MAP.blue;

  return (
    <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm transition-shadow hover:shadow-md">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-slate-500">{title}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
            {value ?? 0}
          </p>
          {subtitle && (
            <p className="mt-1.5 text-xs font-medium text-slate-400">
              {subtitle}
            </p>
          )}
        </div>
        {Icon && (
          <div
            className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${palette.iconBg}`}
          >
            {isValidElement(Icon) ? Icon : <Icon className="h-6 w-6" />}
          </div>
        )}
      </div>
    </div>
  );
}
