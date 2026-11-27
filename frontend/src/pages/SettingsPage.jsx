import { useCallback, useEffect } from 'react';
import {
  AlertCircle,
  Cpu,
  Info,
  RefreshCw,
  Server,
  ShieldCheck,
  User,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import { modelAPI } from '../services/api';
import { useApi } from '../hooks/useApi';
import Badge from '../components/ui/Badge';
import LoadingSkeleton from '../components/ui/LoadingSkeleton';
import { formatConfidence, formatDate } from '../utils/formatters';

export default function SettingsPage() {
  const { user, logout } = useAuth();
  const {
    data: modelStatus,
    loading: modelLoading,
    error: modelError,
    execute: fetchModelStatus,
  } = useApi(modelAPI.getStatus);

  const loadStatus = useCallback(async () => {
    await fetchModelStatus();
  }, [fetchModelStatus]);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const handleRefreshModel = async () => {
    const res = await fetchModelStatus();
    if (res) {
      toast.success('Model status refreshed');
    } else {
      toast.error('Unable to reach AI model service');
    }
  };

  const isModelOnline =
    modelStatus?.is_loaded === true ||
    modelStatus?.loaded === true ||
    modelStatus?.status === 'online' ||
    modelStatus?.status === 'ready' ||
    modelStatus?.status === 'healthy';

  const supportedClasses = Array.isArray(modelStatus?.class_names)
    ? modelStatus.class_names
    : Array.isArray(modelStatus?.classes)
      ? modelStatus.classes
      : Array.isArray(modelStatus?.labels)
        ? modelStatus.labels
        : [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            System Settings
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Manage operator profile, AI inference engine status, and platform metadata.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRefreshModel}
          disabled={modelLoading}
          className="inline-flex items-center gap-2 self-start rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 shadow-sm transition-colors hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${modelLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Model Status</span>
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* User Profile Card */}
        <section className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <div className="mb-5 flex items-center gap-3 border-b border-slate-100 pb-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
              <User className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Operator Profile
              </h3>
              <p className="text-xs text-slate-500">
                Authenticated VisionGuard account
              </p>
            </div>
          </div>

          <dl className="space-y-4 text-sm">
            <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
              <dt className="font-medium text-slate-500">Full Name</dt>
              <dd className="font-semibold text-slate-900">
                {user?.name || user?.full_name || 'Operator'}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
              <dt className="font-medium text-slate-500">Email Address</dt>
              <dd className="font-medium text-slate-900">
                {user?.email || '—'}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
              <dt className="font-medium text-slate-500">Role</dt>
              <dd>
                <Badge
                  status="completed"
                  label={user?.role || 'Inspector'}
                  showDot={false}
                />
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="font-medium text-slate-500">Member Since</dt>
              <dd className="text-slate-700">
                {user?.created_at ? formatDate(user.created_at, 'MMM d, yyyy') : 'Active Session'}
              </dd>
            </div>
          </dl>

          <div className="mt-6 flex justify-end border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={logout}
              className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm font-semibold text-red-600 transition-colors hover:bg-red-100"
            >
              Sign Out of Session
            </button>
          </div>
        </section>

        {/* Model Status Card */}
        <section className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <div className="mb-5 flex items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-50 text-cyan-600">
                <Cpu className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  AI Inference Model
                </h3>
                <p className="text-xs text-slate-500">
                  Live defect detection engine diagnostics
                </p>
              </div>
            </div>
            {!modelLoading && !modelError && modelStatus && (
              <Badge
                status={isModelOnline ? 'online' : 'failed'}
                label={isModelOnline ? 'Online' : modelStatus.status || 'Offline'}
              />
            )}
          </div>

          {modelLoading ? (
            <LoadingSkeleton variant="text" rows={5} />
          ) : modelError ? (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              <div className="flex items-start gap-2.5">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <div className="flex-1">
                  <p className="font-semibold">Unable to fetch model status</p>
                  <p className="mt-1 text-xs text-red-600">{modelError}</p>
                  <button
                    type="button"
                    onClick={loadStatus}
                    className="mt-3 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
                  >
                    Retry Connection
                  </button>
                </div>
              </div>
            </div>
          ) : !modelStatus ? (
            <p className="text-sm text-slate-500">
              No model telemetry returned by the server.
            </p>
          ) : (
            <div className="space-y-4 text-sm">
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <span className="font-medium text-slate-500">Model Name</span>
                <span className="font-semibold text-slate-900">
                  {modelStatus.model_name || modelStatus.name || 'VisionGuard YOLOv8'}
                </span>
              </div>
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <span className="font-medium text-slate-500">Version</span>
                <span className="font-mono text-xs font-semibold text-slate-800">
                  {modelStatus.model_version || modelStatus.version || 'v1.0.0'}
                </span>
              </div>
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <span className="font-medium text-slate-500">Compute Device</span>
                <span className="inline-flex items-center gap-1.5 font-medium text-slate-800">
                  <Server className="h-3.5 w-3.5 text-slate-400" />
                  {String(modelStatus.device || 'CPU').toUpperCase()}
                </span>
              </div>
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <span className="font-medium text-slate-500">
                  Default Threshold
                </span>
                <span className="font-semibold text-slate-900">
                  {modelStatus.default_confidence_threshold !== undefined
                    ? formatConfidence(modelStatus.default_confidence_threshold)
                    : modelStatus.confidence_threshold !== undefined
                      ? formatConfidence(modelStatus.confidence_threshold)
                      : '25.0%'}
                </span>
              </div>
              <div>
                <span className="mb-2 block font-medium text-slate-500">
                  Detected Defect Classes
                </span>
                {supportedClasses.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {supportedClasses.map((cls) => (
                      <span
                        key={cls}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                      >
                        {cls}
                      </span>
                    ))}
                  </div>
                ) : (
                  <span className="text-xs text-slate-400">
                    All configured model defect classes active
                  </span>
                )}
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Application Metadata */}
      <section className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
        <div className="mb-4 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700">
            <Info className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Application Information
            </h3>
            <p className="text-xs text-slate-500">
              VisionGuard Industrial Quality Assurance Suite
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 rounded-xl bg-slate-50 p-4 text-sm sm:grid-cols-3">
          <div>
            <p className="text-xs font-medium text-slate-500">Platform</p>
            <p className="mt-1 flex items-center gap-1.5 font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-blue-600" />
              VisionGuard AI v1.0.0
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-slate-500">API Gateway</p>
            <p className="mt-1 font-mono text-xs font-medium text-slate-700">
              /api (Proxied to Backend :8000)
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-slate-500">Storage Endpoint</p>
            <p className="mt-1 font-mono text-xs font-medium text-slate-700">
              /storage (Image &amp; Report Assets)
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
