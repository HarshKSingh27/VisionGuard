import { format, isValid, parseISO } from 'date-fns';

/**
 * Format an ISO string or Date object into a human-readable timestamp.
 */
export function formatDate(dateInput, pattern = 'MMM d, yyyy HH:mm') {
  if (!dateInput) return '—';
  let parsed = dateInput;
  if (typeof dateInput === 'string') {
    parsed = parseISO(dateInput);
    if (!isValid(parsed)) {
      parsed = new Date(dateInput);
    }
  }
  if (!(parsed instanceof Date) || !isValid(parsed)) {
    return '—';
  }
  return format(parsed, pattern);
}

/**
 * Format a confidence score (0-1 float or 0-100 percentage) as a percentage string.
 */
export function formatConfidence(value, decimals = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  const num = Number(value);
  const pct = num <= 1 ? num * 100 : num;
  return `${pct.toFixed(decimals)}%`;
}

/**
 * Format byte size into human-readable units (B, KB, MB, GB).
 */
export function formatFileSize(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) {
    return '0 B';
  }
  const size = Number(bytes);
  if (size <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const idx = Math.min(Math.floor(Math.log(size) / Math.log(1024)), units.length - 1);
  const scaled = size / Math.pow(1024, idx);
  return `${scaled.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

/**
 * Truncate text to a maximum length with ellipsis.
 */
export function truncateText(text, maxLength = 40) {
  if (!text) return '';
  const str = String(text);
  if (str.length <= maxLength) return str;
  return `${str.slice(0, Math.max(0, maxLength - 3))}...`;
}

/**
 * Resolve backend image/storage paths so they route through Vite's /storage proxy.
 */
export function resolveStorageUrl(path) {
  if (!path) return null;
  const str = String(path).trim();
  if (!str) return null;
  if (
    str.startsWith('http://') ||
    str.startsWith('https://') ||
    str.startsWith('blob:') ||
    str.startsWith('data:')
  ) {
    return str;
  }
  if (str.startsWith('/storage/')) return str;
  if (str.startsWith('storage/')) return `/${str}`;
  if (str.startsWith('/')) return `/storage${str}`;
  return `/storage/${str}`;
}

/**
 * Format bounding box coordinates from array or object shapes.
 */
export function formatBoundingBox(bbox) {
  if (!bbox) return '—';
  if (Array.isArray(bbox) && bbox.length >= 4) {
    const [x1, y1, x2, y2] = bbox.map((n) => Math.round(Number(n)));
    return `[${x1}, ${y1}, ${x2}, ${y2}]`;
  }
  if (typeof bbox === 'object') {
    if ('x1' in bbox && 'y1' in bbox && 'x2' in bbox && 'y2' in bbox) {
      return `[${Math.round(bbox.x1)}, ${Math.round(bbox.y1)}, ${Math.round(bbox.x2)}, ${Math.round(bbox.y2)}]`;
    }
    if ('x' in bbox && 'y' in bbox && 'width' in bbox && 'height' in bbox) {
      return `x:${Math.round(bbox.x)}, y:${Math.round(bbox.y)}, ${Math.round(bbox.width)}×${Math.round(bbox.height)}`;
    }
  }
  return String(bbox);
}

/**
 * Extract a readable error message from Axios or standard Error objects.
 */
export function extractErrorMessage(err, fallback = 'An unexpected error occurred') {
  if (!err) return fallback;
  if (typeof err === 'string') return err;
  const data = err?.response?.data;
  if (data) {
    if (Array.isArray(data.details) && data.details.length > 0) {
      return data.details
        .map((item) => {
          if (typeof item === 'string') return item;
          const field = Array.isArray(item?.loc)
            ? item.loc.filter((part) => part !== 'body').join('.')
            : '';
          const msg = (item?.msg || String(item)).replace(/^Value error,\s*/i, '');
          return field ? `${field}: ${msg}` : msg;
        })
        .join('; ');
    }
    if (typeof data.detail === 'string') return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail.map((item) => item?.msg || String(item)).join(', ');
    }
    if (typeof data.message === 'string') return data.message;
    if (typeof data.error === 'string') return data.error;
  }
  if (err.message) return err.message;
  return fallback;
}

/**
 * Trigger browser file download from a Blob or BlobPart.
 */
export function triggerBlobDownload(blobData, filename = 'visionguard-report.pdf') {
  const blob = blobData instanceof Blob ? blobData : new Blob([blobData], { type: 'application/pdf' });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

/**
 * Normalize daily inspection trend payloads from the dashboard API.
 */
export function normalizeTrendsData(trendsRaw) {
  const rawTrends = Array.isArray(trendsRaw)
    ? trendsRaw
    : trendsRaw?.trends || trendsRaw?.items || [];
  return Array.isArray(rawTrends)
    ? rawTrends.map((item) => ({
        date: item.date || item.label || item.period || '',
        total: Number(item.total ?? item.total_inspections ?? item.count ?? 0),
        defective: Number(item.defective ?? item.defective_count ?? 0),
        clean: Number(item.clean ?? item.clean_count ?? 0),
      }))
    : [];
}
