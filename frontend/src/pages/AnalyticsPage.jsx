import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  BarChart3,
  PieChart as PieChartIcon,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { dashboardAPI, inspectionAPI } from '../services/api';
import { useApi } from '../hooks/useApi';
import LoadingSkeleton from '../components/ui/LoadingSkeleton';
import EmptyState from '../components/ui/EmptyState';
import { normalizeTrendsData } from '../utils/formatters';

const PIE_COLORS = ['#ef4444', '#10b981'];
const BAR_COLORS = ['#2563eb', '#06b6d4', '#3b82f6', '#0ea5e9', '#6366f1'];

function buildConfidenceBuckets(inspectionsRaw) {
  const buckets = [
    { range: '<50%', count: 0 },
    { range: '50-65%', count: 0 },
    { range: '65-80%', count: 0 },
    { range: '80-90%', count: 0 },
    { range: '90-100%', count: 0 },
  ];

  const list = Array.isArray(inspectionsRaw)
    ? inspectionsRaw
    : inspectionsRaw?.items || inspectionsRaw?.inspections || [];

  if (!Array.isArray(list)) return [];

  let foundAny = false;
  list.forEach((insp) => {
    const detections = Array.isArray(insp.detections) ? insp.detections : [];
    detections.forEach((det) => {
      const rawScore = Number(det.confidence ?? det.score);
      if (Number.isNaN(rawScore)) return;
      foundAny = true;
      const pct = rawScore <= 1 ? rawScore * 100 : rawScore;
      if (pct < 50) buckets[0].count += 1;
      else if (pct < 65) buckets[1].count += 1;
      else if (pct < 80) buckets[2].count += 1;
      else if (pct < 90) buckets[3].count += 1;
      else buckets[4].count += 1;
    });
  });

  return foundAny ? buckets : [];
}

export default function AnalyticsPage() {
  const [days, setDays] = useState(30);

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
    data: listData,
    loading: listLoading,
    error: listError,
    execute: fetchList,
  } = useApi(inspectionAPI.list);

  const loadAnalytics = useCallback(async () => {
    await Promise.all([
      fetchSummary(),
      fetchDistribution(),
      fetchTrends({ days }),
      fetchList({ per_page: 100 }),
    ]);
  }, [days, fetchSummary, fetchDistribution, fetchTrends, fetchList]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const loading =
    summaryLoading || distLoading || trendsLoading || listLoading;
  const error = summaryError || distError || trendsError || listError;

  const rawDist = Array.isArray(distData)
    ? distData
    : distData?.distribution || distData?.items || [];
  const categoryData = Array.isArray(rawDist)
    ? rawDist.map((item) => ({
        category:
          item.category ||
          item.class_name ||
          item.defect_class ||
          item.name ||
          'Unknown',
        count: Number(item.count ?? item.value ?? 0),
      }))
    : [];

  const trendsData = normalizeTrendsData(trendsRaw);

  const summary = summaryData || {};
  const defectiveCount = Number(
    summary.defective_count ?? summary.defective_inspections ?? summary.defective ?? 0
  );
  const cleanCount = Number(
    summary.clean_count ?? summary.clean_inspections ?? summary.clean ?? 0
  );
  const pieData =
    defectiveCount + cleanCount > 0
      ? [
          { name: 'Defective', value: defectiveCount },
          { name: 'Clean', value: cleanCount },
        ]
      : [];

  const confidenceData = Array.isArray(summary.confidence_distribution)
    ? summary.confidence_distribution
    : buildConfidenceBuckets(listData);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Quality Analytics
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Deep statistical insights across defect classes, trends, and model confidence.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            aria-label="Select timeframe"
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 shadow-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
          >
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>

          <button
            type="button"
            onClick={loadAnalytics}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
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
            onClick={loadAnalytics}
            className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      )}

      {/* Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 1. Defects by Category */}
        {distLoading && !distData ? (
          <LoadingSkeleton variant="chart" />
        ) : (
          <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Defects by Category
              </h3>
              <p className="text-xs text-slate-500">
                Frequency breakdown across detected defect types
              </p>
            </div>
            {categoryData.length === 0 ? (
              <EmptyState
                icon={BarChart3}
                title="No category data available"
                description="Run quality inspections to populate defect class frequencies."
                className="border-0 py-10 shadow-none"
              />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={categoryData}
                    margin={{ top: 10, right: 12, left: -12, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis
                      dataKey="category"
                      tick={{ fontSize: 12, fill: '#64748b' }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 12, fill: '#64748b' }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '0.75rem',
                        borderColor: '#e2e8f0',
                      }}
                    />
                    <Bar dataKey="count" name="Detections" radius={[6, 6, 0, 0]}>
                      {categoryData.map((entry, idx) => (
                        <Cell
                          key={entry.category}
                          fill={BAR_COLORS[idx % BAR_COLORS.length]}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}

        {/* 2. Defective vs Clean PieChart */}
        {summaryLoading && !summaryData ? (
          <LoadingSkeleton variant="chart" />
        ) : (
          <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Defective vs. Clean Ratio
              </h3>
              <p className="text-xs text-slate-500">
                Overall pass/fail distribution across inspected units
              </p>
            </div>
            {pieData.length === 0 ? (
              <EmptyState
                icon={PieChartIcon}
                title="No inspection outcomes yet"
                description="Pass/fail ratios will render once inspections complete."
                className="border-0 py-10 shadow-none"
              />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={60}
                      outerRadius={95}
                      paddingAngle={4}
                    >
                      {pieData.map((entry, idx) => (
                        <Cell
                          key={entry.name}
                          fill={PIE_COLORS[idx % PIE_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        borderRadius: '0.75rem',
                        borderColor: '#e2e8f0',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '0.85rem' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}

        {/* 3. Inspection Trends LineChart */}
        {trendsLoading && !trendsRaw ? (
          <LoadingSkeleton variant="chart" />
        ) : (
          <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Inspection Volume Trends
              </h3>
              <p className="text-xs text-slate-500">
                Daily inspection throughput and defect occurrences
              </p>
            </div>
            {trendsData.length === 0 ? (
              <EmptyState
                icon={TrendingUp}
                title="No trend data for selected period"
                description="Try selecting a wider timeframe or run new inspections."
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
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 12, fill: '#64748b' }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '0.75rem',
                        borderColor: '#e2e8f0',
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

        {/* 4. Confidence Distribution */}
        {listLoading && !listData ? (
          <LoadingSkeleton variant="chart" />
        ) : (
          <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Confidence Score Distribution
              </h3>
              <p className="text-xs text-slate-500">
                Histogram of model prediction confidence levels across detections
              </p>
            </div>
            {confidenceData.length === 0 ? (
              <EmptyState
                icon={BarChart3}
                title="No detection confidence data"
                description="Confidence buckets appear when bounding box detections are recorded."
                className="border-0 py-10 shadow-none"
              />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={confidenceData}
                    margin={{ top: 10, right: 12, left: -12, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis
                      dataKey="range"
                      tick={{ fontSize: 12, fill: '#64748b' }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 12, fill: '#64748b' }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '0.75rem',
                        borderColor: '#e2e8f0',
                      }}
                    />
                    <Bar
                      dataKey="count"
                      name="Detections"
                      fill="#06b6d4"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
