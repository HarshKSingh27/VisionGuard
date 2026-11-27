import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  Search,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { inspectionAPI, reportAPI } from '../services/api';
import { useApi } from '../hooks/useApi';
import Badge from '../components/ui/Badge';
import EmptyState from '../components/ui/EmptyState';
import LoadingSkeleton from '../components/ui/LoadingSkeleton';
import {
  extractErrorMessage,
  formatDate,
  triggerBlobDownload,
  truncateText,
} from '../utils/formatters';

const PAGE_SIZE = 10;

function extractItems(raw, page) {
  if (!raw) return { items: [], total: 0, totalPages: 1 };
  if (Array.isArray(raw)) {
    return { items: raw, total: raw.length, totalPages: 1 };
  }
  const items = raw.items || raw.inspections || raw.results || raw.data || [];
  const total = Number(raw.total ?? raw.count ?? items.length);
  const totalPages = Math.max(
    1,
    Number(raw.pages ?? raw.total_pages ?? Math.ceil(total / PAGE_SIZE)) ||
      (items.length === PAGE_SIZE ? page + 1 : 1)
  );
  return { items, total, totalPages };
}

export default function ReportsPage() {
  const { data, loading, error, execute } = useApi(inspectionAPI.list);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [downloadingId, setDownloadingId] = useState(null);

  const loadReports = useCallback(() => {
    const params = { page, per_page: PAGE_SIZE };
    if (search.trim()) params.search = search.trim();
    execute(params);
  }, [page, search, execute]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadReports();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadReports]);

  const handleDownload = async (item) => {
    const id = item.inspection_id || item.id || item._id;
    if (!id) {
      toast.error('Inspection ID is missing for this report.');
      return;
    }
    setDownloadingId(id);
    try {
      const blob = await reportAPI.getReport(id);
      triggerBlobDownload(blob, `visionguard-report-${id}.pdf`);
      toast.success(`Report downloaded for inspection #${id}`);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to generate PDF report.'));
    } finally {
      setDownloadingId(null);
    }
  };

  const { items, total, totalPages } = extractItems(data, page);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Inspection Reports
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Generate and export downloadable PDF quality audit reports for any inspection.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search inspection reports..."
            className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 shadow-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
          />
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700"
        >
          <div className="flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={loadReports}
            className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      )}

      {loading && !data ? (
        <LoadingSkeleton variant="table" rows={6} columns={5} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No inspection reports available"
          description={
            search
              ? 'No inspections matched your search query.'
              : 'Complete an inspection first to generate downloadable PDF quality reports.'
          }
          actionLabel={search ? 'Clear Search' : 'Run New Inspection'}
          onAction={search ? () => setSearch('') : undefined}
          actionTo={search ? undefined : '/inspect'}
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3.5">Inspection</th>
                  <th className="px-6 py-3.5">Date</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5">Defects</th>
                  <th className="px-6 py-3.5 text-right">PDF Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {items.map((item) => {
                  const id = item.inspection_id || item.id || item._id;
                  const defectCount = Number(
                    item.total_defects ??
                      item.defect_count ??
                      item.detections?.length ??
                      0
                  );
                  const isDownloading = downloadingId === id;

                  return (
                    <tr key={id} className="hover:bg-slate-50">
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                            <FileText className="h-4 w-4" />
                          </div>
                          <div>
                            <p className="font-semibold text-slate-900">
                              {truncateText(
                                item.filename ||
                                  item.image_name ||
                                  `Inspection #${id}`,
                                36
                              )}
                            </p>
                            <p className="font-mono text-xs text-slate-400">
                              ID: {id}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-6 py-4 text-slate-500">
                        {formatDate(item.created_at || item.timestamp)}
                      </td>
                      <td className="whitespace-nowrap px-6 py-4">
                        <Badge status={item.status || 'completed'} />
                      </td>
                      <td className="whitespace-nowrap px-6 py-4">
                        <span
                          className={`font-semibold ${
                            defectCount > 0 ? 'text-red-600' : 'text-emerald-600'
                          }`}
                        >
                          {defectCount} {defectCount === 1 ? 'defect' : 'defects'}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-6 py-4 text-right">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/inspections/${id}`}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                            <span>Details</span>
                          </Link>
                          <button
                            type="button"
                            onClick={() => handleDownload(item)}
                            disabled={isDownloading}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-blue-700 disabled:opacity-60"
                          >
                            {isDownloading ? (
                              <>
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                <span>Generating...</span>
                              </>
                            ) : (
                              <>
                                <Download className="h-3.5 w-3.5" />
                                <span>Download PDF</span>
                              </>
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Pagination */}
      {items.length > 0 && (
        <div className="flex flex-col items-center justify-between gap-3 rounded-xl border border-slate-200/80 bg-white px-5 py-3.5 text-sm shadow-sm sm:flex-row">
          <p className="text-slate-500">
            Page <span className="font-semibold text-slate-900">{page}</span> of{' '}
            <span className="font-semibold text-slate-900">{totalPages}</span> (
            {total} total reports)
          </p>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1 || loading}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <ChevronLeft className="h-4 w-4" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages || loading}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span>Next</span>
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
