const STATUS_STYLES = {
  completed: {
    wrapper: 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20',
    dot: 'bg-emerald-500',
    label: 'Completed',
  },
  clean: {
    wrapper: 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20',
    dot: 'bg-emerald-500',
    label: 'Clean',
  },
  online: {
    wrapper: 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20',
    dot: 'bg-emerald-500',
    label: 'Online',
  },
  pending: {
    wrapper: 'bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-600/20',
    dot: 'bg-amber-500',
    label: 'Pending',
  },
  processing: {
    wrapper: 'bg-blue-50 text-blue-700 ring-1 ring-inset ring-blue-600/20',
    dot: 'bg-blue-500 animate-pulse',
    label: 'Processing',
  },
  failed: {
    wrapper: 'bg-red-50 text-red-700 ring-1 ring-inset ring-red-600/20',
    dot: 'bg-red-500',
    label: 'Failed',
  },
  defective: {
    wrapper: 'bg-red-50 text-red-700 ring-1 ring-inset ring-red-600/20',
    dot: 'bg-red-500',
    label: 'Defective',
  },
};

export default function Badge({
  status = 'pending',
  label,
  size = 'md',
  showDot = true,
  className = '',
}) {
  const normalized = String(status || 'pending').toLowerCase();
  const style = STATUS_STYLES[normalized] || {
    wrapper: 'bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-600/15',
    dot: 'bg-slate-500',
    label: status || 'Unknown',
  };

  const sizeClass =
    size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium capitalize ${sizeClass} ${style.wrapper} ${className}`}
    >
      {showDot && <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />}
      {label || style.label}
    </span>
  );
}
