import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Eye,
  FilterX,
  ImageOff,
  LayoutGrid,
  List,
  Loader2,
  Plus,
  Search,
  Trash2,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { inspectionAPI } from '../services/api';
import { useApi } from '../hooks/useApi';
import Badge from '../components/ui/Badge';
import EmptyState from '../components/ui/EmptyState';
import LoadingSkeleton from '../components/ui/LoadingSkeleton';
import Modal from '../components/ui/Modal';
import {
  extractErrorMessage,
  formatDate,
  resolveStorageUrl,
  truncateText,
} from '../utils/formatters';

const PAGE_SIZE = 10;

const DEFECT_CLASSES = [
  'crazing',
  'inclusion',
  'patches',
  'pitted_surface',
  'rolled-in_scale',
  'scratches',
];

function getInspectionId(item) {
  return item?.inspection_id || item?.id || item?._id || '';
}

function normalizeListResponse(raw, currentPage) {
  if (!raw) {
    return { items: [], total: 0, totalPages: 1 };
  }
  if (Array.isArray(raw)) {
    return { items: raw, total: raw.length, totalPages: 1 };
  }
  const items = raw.items || raw.inspections || raw.results || raw.data || [];
  const total = Number(raw.total ?? raw.count ?? items.length);
  const totalPages = Math.max(
    1,
    Number(raw.pages ?? raw.total_pages ?? Math.ceil(total / PAGE_SIZE)) ||
      (items.length === PAGE_SIZE ? currentPage + 1 : 1)
  );
  return { items, total, totalPages };
}

export default function HistoryPage() {
  const navigate = useNavigate();
  const { data, loading, error, execute } = useApi(inspectionAPI.list);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [defectClassFilter, setDefectClassFilter] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [page, setPage] = useState(1);
  const [viewMode, setViewMode] = useState('table');

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const fetchInspections = useCallback(() => {
    const params = {
      page,
      per_page: PAGE_SIZE,
    };
    if (search.trim()) params.search = search.trim();
    if (statusFilter) params.status = statusFilter;
    if (defectClassFilter) params.defect_class = defectClassFilter;
    if (startDate) params.date_from = startDate;
    if (endDate) params.date_to = endDate;

    execute(params);
  }, [
    page,
    search,
    statusFilter,
    defectClassFilter,
    startDate,
    endDate,
    execute,
  ]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchInspections();
    }, 200);
    return () => clearTimeout(timer);
  }, [fetchInspections]);

  const { items, total, totalPages } = normalizeListResponse(data, page);

  const hasActiveFilters = Boolean(
    search || statusFilter || defectClassFilter || startDate || endDate
  );

  const handleResetFilters = () => {
    setSearch('');
    setStatusFilter('');
    setDefectClassFilter('');
    setStartDate('');
    setEndDate('');
    setPage(1);
  };

  const handleConfirmDelete = async () => {
    const targetId = getInspectionId(deleteTarget);
    if (!targetId) return;
    setDeleting(true);
    try {
      await inspectionAPI.delete(targetId);
      toast.success('Inspection deleted');
      setDeleteTarget(null);
      if (items.length === 1 && page > 1) {
        setPage((p) => p - 1);
      } else {
        fetchInspections();
      }
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to delete inspection.'));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Inspection History
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Browse, filter, and manage all recorded quality inspections.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
            <button
              type="button"
              onClick={() => setViewMode('table')}
              aria-label="Table view"
              className={`rounded-lg p-1.5 transition-colors ${
                viewMode === 'table'
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              <List className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => setViewMode('grid')}
              aria-label="Grid view"
              className={`rounded-lg p-1.5 transition-colors ${
                viewMode === 'grid'
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
          </div>

          <Link
            to="/inspect"
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            <span>New Inspection</span>
          </Link>
        </div>
      </div>

      {/* Filters Row */}
      <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-sm">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search filename or inspection ID..."
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="processing">Processing</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
          </select>

          <select
            aria-label="Filter by defect class"
            value={defectClassFilter}
            onChange={(e) => {
              setDefectClassFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="">All Defect Classes</option>
            {DEFECT_CLASSES.map((cls) => (
              <option key={cls} value={cls}>
                {cls.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
              </option>
            ))}
          </select>

          <input
            type="date"
            aria-label="Start date"
            value={startDate}
            onChange={(e) => {
              setStartDate(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
          />

          <div className="flex gap-2">
            <input
              type="date"
              aria-label="End date"
              value={endDate}
              onChange={(e) => {
                setEndDate(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
            />
            {hasActiveFilters && (
              <button
                type="button"
                onClick={handleResetFilters}
                title="Clear filters"
                aria-label="Clear filters"
                className="inline-flex shrink-0 items-center justify-center rounded-lg border border-slate-300 bg-slate-50 px-2.5 text-slate-600 hover:bg-slate-100"
              >
                <FilterX className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Error Banner */}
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
            onClick={fetchInspections}
            className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      )}

      {/* Results Area */}
      {loading && !data ? (
        <LoadingSkeleton variant="table" rows={6} columns={5} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Search}
          title={
            hasActiveFilters
              ? 'No matching inspections found'
              : 'No inspection history yet'
          }
          description={
            hasActiveFilters
              ? 'Try adjusting your search query, status, or date filters.'
              : 'Upload an industrial sample image to create your first inspection record.'
          }
          actionLabel={hasActiveFilters ? 'Clear Filters' : 'Run New Inspection'}
          onAction={hasActiveFilters ? handleResetFilters : undefined}
          actionTo={hasActiveFilters ? undefined : '/inspect'}
        />
      ) : viewMode === 'grid' ? (
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => {
            const itemId = getInspectionId(item);
            const thumb = resolveStorageUrl(
              item.annotated_image_url ||
                item.annotated_image ||
                item.original_image_url ||
                item.image_url
            );
            const defectCount = Number(
              item.total_defects ?? item.defect_count ?? item.detections?.length ?? 0
            );

            return (
              <div
                key={itemId}
                onClick={() => navigate(`/inspections/${itemId}`)}
                className="group cursor-pointer overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm transition hover:shadow-md"
              >
                <div className="flex h-44 items-center justify-center bg-slate-900">
                  {thumb ? (
                    <img
                      src={thumb}
                      alt={item.filename || `Inspection ${itemId}`}
                      className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-105"
                    />
                  ) : (
                    <ImageOff className="h-8 w-8 text-slate-500" />
                  )}
                </div>
                <div className="p-5">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="truncate text-sm font-semibold text-slate-900">
                      {item.filename || item.image_name || `Inspection #${itemId}`}
                    </h3>
                    <Badge status={item.status || 'completed'} size="sm" />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {formatDate(item.created_at || item.timestamp)}
                  </p>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <span
                      className={`text-xs font-semibold ${
                        defectCount > 0 ? 'text-red-600' : 'text-emerald-600'
                      }`}
                    >
                      {defectCount} {defectCount === 1 ? 'defect' : 'defects'}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeleteTarget(item);
                      }}
                      aria-label="Delete inspection"
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3.5">Sample</th>
                  <th className="px-6 py-3.5">Date</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5">Defects</th>
                  <th className="px-6 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {items.map((item) => {
                  const itemId = getInspectionId(item);
                  const thumb = resolveStorageUrl(
                    item.annotated_image_url ||
                      item.annotated_image ||
                      item.original_image_url ||
                      item.image_url
                  );
                  const defectCount = Number(
                    item.total_defects ??
                      item.defect_count ??
                      item.detections?.length ??
                      0
                  );

                  return (
                    <tr
                      key={itemId}
                      onClick={() => navigate(`/inspections/${itemId}`)}
                      className="cursor-pointer transition-colors hover:bg-slate-50"
                    >
                      <td className="px-6 py-3.5">
                        <div className="flex items-center gap-3">
                          <div className="flex h-11 w-14 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-slate-200 bg-slate-100">
                            {thumb ? (
                              <img
                                src={thumb}
                                alt=""
                                className="h-full w-full object-cover"
                              />
                            ) : (
                              <ImageOff className="h-4 w-4 text-slate-400" />
                            )}
                          </div>
                          <div>
                            <p className="font-semibold text-slate-900">
                              {truncateText(
                                item.filename ||
                                  item.image_name ||
                                  `Inspection #${itemId}`,
                                36
                              )}
                            </p>
                            <p className="font-mono text-xs text-slate-400">
                              ID: {itemId}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-6 py-3.5 text-slate-500">
                        {formatDate(item.created_at || item.timestamp)}
                      </td>
                      <td className="whitespace-nowrap px-6 py-3.5">
                        <Badge status={item.status || 'completed'} />
                      </td>
                      <td className="whitespace-nowrap px-6 py-3.5">
                        <span
                          className={`font-semibold ${
                            defectCount > 0 ? 'text-red-600' : 'text-emerald-600'
                          }`}
                        >
                          {defectCount} {defectCount === 1 ? 'defect' : 'defects'}
                        </span>
                      </td>
                      <td
                        className="whitespace-nowrap px-6 py-3.5 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/inspections/${itemId}`}
                            className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-blue-600 hover:bg-blue-50"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            <span>View</span>
                          </Link>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(item)}
                            aria-label="Delete inspection"
                            className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            <span>Delete</span>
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
            {total} total records)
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

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(deleteTarget)}
        onClose={() => !deleting && setDeleteTarget(null)}
        title="Delete Inspection"
        actions={
          <>
            <button
              type="button"
              disabled={deleting}
              onClick={() => setDeleteTarget(null)}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={deleting}
              onClick={handleConfirmDelete}
              className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {deleting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Deleting...</span>
                </>
              ) : (
                <span>Delete Inspection</span>
              )}
            </button>
          </>
        }
      >
        <p>
          Are you sure you want to permanently delete{' '}
          <span className="font-semibold text-slate-900">
            {deleteTarget?.filename || `Inspection #${getInspectionId(deleteTarget)}`}
          </span>
          ? This action cannot be undone.
        </p>
      </Modal>
    </div>
  );
}
