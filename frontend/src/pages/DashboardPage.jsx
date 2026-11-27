import { useCallback, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Bug,
  CheckCircle2,
  Plus,
  RefreshCw,
  ScanSearch,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { dashboardAPI } from '../services/api';
import { useApi } from '../hooks/useApi';
import StatsCard from '../components/ui/StatsCard';
import Badge from '../components/ui/Badge';
import LoadingSkeleton from '../components/ui/LoadingSkeleton';
import EmptyState from '../components/ui/EmptyState';
import { formatDate, truncateText } from '../utils/formatters';

function normalizeDistribution(raw) {
  const list = Array.isArray(raw)
    ? raw
    : raw?.distribution || raw?.items || raw?.data || [];
  if (!Array.isArray(list)) return [];
  return list.map((item) => ({
    name:
      item.category ||
      item.class_name ||
      item.defect_class ||
      item.label ||
      item.name ||
      'Unknown',
    count: Number(item.count ?? item.value ?? item.total ?? 0),
  }));
}

function normalizeTrends(raw) {
  const list = Array.isArray(raw)
    ? raw
    : raw?.trends || raw?.items || raw?.data || [];
  if (!Array.isArray(list)) return [];
  return list.map((item) => ({
    date: item.date || item.label || item.period || item.day || '',
    total: Number(item.total ?? item.total_inspections ?? item.count ?? 0),
    defective: Number(item.defective ?? item.defective_count ?? 0),
    clean: Number(item.clean ?? item.clean_count ?? 0),
  }));
}

function normalizeRecent(raw) {
  const list = Array.isArray(raw)
    ? raw
    : raw?.inspections || raw?.items || raw?.recent || raw?.data || [];
  return Array.isArray(list) ? list.slice(0, 5) : [];
}

export default function DashboardPage() {
  const navigate = useNavigate();

  const {
    data: summaryData,
    loading: summaryLoading,
    error: summaryError,
    execute: fetchSummary,
  } = useApi(dashboardAPI.getSummary);

  const {
    data: distData,
    loading: distLoading,
    error: distError,
    execute: fetchDistribution,
  } = useApi(dashboardAPI.getDefectDistribution);

  const {
    data: trendsRaw,
    loading: trendsLoading,
    error: trendsError,
    execute: fetchTrends,
  } = useApi(dashboardAPI.getTrends);

  const {
    data: recentRaw,
    loading: recentLoading,
    error: recentError,
    execute: fetchRecent,
  } = useApi(dashboardAPI.getRecent);

  const loadDashboard = useCallback(async () => {
    await Promise.all([
      fetchSummary(),
      fetchDistribution(),
      fetchTrends(),
      fetchRecent({ limit: 5 }),
    ]);
  }, [fetchSummary, fetchDistribution, fetchTrends, fetchRecent]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const isLoading =
    summaryLoading || distLoading || trendsLoading || recentLoading;

  const firstError =
    summaryError || distError || trendsError || recentError;

  const summary = summaryData || {};
  const totalInspections = Number(
    summary.total_inspections ?? summary.total ?? 0
  );
  const defectiveCount = Number(
    summary.defective_count ?? summary.defective_inspections ?? summary.defective ?? 0
  );
  const cleanCount = Number(
    summary.clean_count ?? summary.clean_inspections ?? summary.clean ?? 0
  );
  const totalDefects = Number(summary.total_defects ?? summary.defects ?? 0);

  const distributionData = normalizeDistribution(distData);
  const trendsData = normalizeTrends(trendsRaw);
  const recentInspections = normalizeRecent(recentRaw);

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Production Quality Overview
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Real-time AI defect detection metrics and recent inspection activity.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadDashboard}
            disabled={isLoading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 shadow-sm transition-colors hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          <Link
            to="/inspect"
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            <span>New Inspection</span>
          </Link>
        </div>
      </div>

      {/* Error Banner */}
      {firstError && (
        <div
          role="alert"
          className="flex flex-col justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700 sm:flex-row sm:items-center"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <span className="font-semibold">Failed to load dashboard data: </span>
              <span>{firstError}</span>
            </div>
          </div>
          <button
            type="button"
            onClick={loadDashboard}
            className="self-start rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700 sm:self-auto"
          >
            Retry
          </button>
        </div>
      )}

      {/* 4 Stats Cards */}
      {summaryLoading && !summaryData ? (
        <LoadingSkeleton variant="card" count={4} />
      ) : (
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 xl:grid-cols-4">
          <StatsCard
            icon={ScanSearch}
            title="Total Inspections"
            value={totalInspections.toLocaleString()}
            color="blue"
            subtitle="All processed items"
          />
          <StatsCard
            icon={AlertTriangle}
            title="Defective"
            value={defectiveCount.toLocaleString()}
            color="red"
            subtitle="Flagged with anomalies"
          />
          <StatsCard
            icon={CheckCircle2}
            title="Clean"
            value={cleanCount.toLocaleString()}
            color="green"
            subtitle="Passed quality check"
          />
          <StatsCard
            icon={Bug}
            title="Total Defects"
            value={totalDefects.toLocaleString()}
            color="amber"
            subtitle="Detected across runs"
          />
        </div>
      )}

      {/* Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Defect Distribution BarChart */}
        {distLoading && !distData ? (
          <LoadingSkeleton variant="chart" />
        ) : (
          <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Defect Distribution
              </h3>
              <p className="text-xs text-slate-500">
                Detected defects grouped by classification category
              </p>
            </div>

            {distributionData.length === 0 ? (
              <EmptyState
                icon={Bug}
                title="No defect distribution data"
                description="Run inspections to see defect breakdowns by class."
                className="border-0 py-10 shadow-none"
              />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={distributionData}
                    margin={{ top: 10, right: 12, left: -12, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis
                      dataKey="name"
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={{ stroke: '#cbd5e1' }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={{ stroke: '#cbd5e1' }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '0.75rem',
                        borderColor: '#e2e8f0',
                        fontSize: '0.875rem',
                      }}
                    />
                    <Bar
                      dataKey="count"
                      name="Defects"
                      fill="#2563eb"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}

        {/* Inspection Trends LineChart */}
        {trendsLoading && !trendsRaw ? (
          <LoadingSkeleton variant="chart" />
        ) : (
          <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Inspection Trends
              </h3>
              <p className="text-xs text-slate-500">
                Volume of clean vs. defective inspections over time
              </p>
            </div>

            {trendsData.length === 0 ? (
              <EmptyState
                icon={ScanSearch}
                title="No trend history yet"
                description="Time-series trends will appear once inspections are logged."
                className="border-0 py-10 shadow-none"
              />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={trendsData}
                    margin={{ top: 10, right: 12, left: -12, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={{ stroke: '#cbd5e1' }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={{ stroke: '#cbd5e1' }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '0.75rem',
                        borderColor: '#e2e8f0',
                        fontSize: '0.875rem',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '0.8rem' }} />
                    <Line
                      type="monotone"
                      dataKey="total"
                      name="Total"
                      stroke="#2563eb"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                      activeDot={{ r: 5 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="defective"
                      name="Defective"
                      stroke="#ef4444"
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="clean"
                      name="Clean"
                      stroke="#10b981"
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Recent Inspections Table */}
      {recentLoading && !recentRaw ? (
        <LoadingSkeleton variant="table" rows={5} columns={5} />
      ) : recentInspections.length === 0 ? (
        <EmptyState
          icon={ScanSearch}
          title="No inspections recorded yet"
          description="Upload a product or component image to run your first AI defect inspection."
          actionLabel="Run First Inspection"
          actionTo="/inspect"
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Recent Inspections
              </h3>
              <p className="text-xs text-slate-500">
                Last 5 quality checks processed by VisionGuard
              </p>
            </div>
            <Link
              to="/inspections"
              className="inline-flex items-center gap-1 text-sm font-semibold text-blue-600 hover:text-blue-700"
            >
              <span>View All</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3.5">Sample / ID</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5">Defects</th>
                  <th className="px-6 py-3.5">Timestamp</th>
                  <th className="px-6 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {recentInspections.map((item) => {
                  const itemId = item.inspection_id || item.id || item._id;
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
                      <td className="whitespace-nowrap px-6 py-4 font-medium text-slate-900">
                        {truncateText(
                          item.filename || item.image_name || `Inspection #${itemId}`,
                          36
                        )}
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
                      <td className="whitespace-nowrap px-6 py-4 text-slate-500">
                        {formatDate(item.created_at || item.timestamp)}
                      </td>
                      <td
                        className="whitespace-nowrap px-6 py-4 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <Link
                          to={`/inspections/${itemId}`}
                          className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-blue-600 hover:bg-blue-50"
                        >
                          <span>Inspect</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
