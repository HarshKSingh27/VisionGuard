import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Cpu,
  Download,
  ImageOff,
  Loader2,
  Maximize2,
  Plus,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { inspectionAPI, reportAPI } from '../services/api';
import { useApi } from '../hooks/useApi';
import Badge from '../components/ui/Badge';
import LoadingSkeleton from '../components/ui/LoadingSkeleton';
import Modal from '../components/ui/Modal';
import {
  extractErrorMessage,
  formatBoundingBox,
  formatConfidence,
  formatDate,
  resolveStorageUrl,
  triggerBlobDownload,
} from '../utils/formatters';

function ImagePanel({ title, src, alt, onZoom }) {
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [src]);

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        {src && !imgError && (
          <button
            type="button"
            onClick={() => onZoom(src, title)}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
          >
            <Maximize2 className="h-3.5 w-3.5" />
            <span>Zoom</span>
          </button>
        )}
      </div>
      <div className="flex h-80 items-center justify-center bg-slate-900 p-3">
        {src && !imgError ? (
          <img
            src={src}
            alt={alt}
            onError={() => setImgError(true)}
            onClick={() => onZoom(src, title)}
            className="max-h-full max-w-full cursor-zoom-in rounded object-contain"
          />
        ) : (
          <div className="flex flex-col items-center gap-2 text-slate-400">
            <ImageOff className="h-8 w-8" />
            <span className="text-xs">Image unavailable</span>
          </div>
        )}
      </div>
    </div>
  );
}

export default function InspectionResultPage() {
  const { id } = useParams();
  const { data: inspection, loading, error, execute } = useApi(
    inspectionAPI.getById
  );

  const [downloading, setDownloading] = useState(false);
  const [zoomImage, setZoomImage] = useState(null);

  const loadInspection = useCallback(() => {
    if (id) {
      execute(id);
    }
  }, [id, execute]);

  useEffect(() => {
    loadInspection();
  }, [loadInspection]);

  const handleDownloadReport = async () => {
    setDownloading(true);
    try {
      const blob = await reportAPI.getReport(id);
      triggerBlobDownload(blob, `visionguard-inspection-${id}.pdf`);
      toast.success('PDF report downloaded');
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to download PDF report.'));
    } finally {
      setDownloading(false);
    }
  };

  if (loading && !inspection) {
    return (
      <div className="space-y-6">
        <LoadingSkeleton variant="card" count={4} />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <LoadingSkeleton variant="chart" />
          <LoadingSkeleton variant="chart" />
        </div>
        <LoadingSkeleton variant="table" rows={4} columns={4} />
      </div>
    );
  }

  if (error && !inspection) {
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-red-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-600">
          <AlertCircle className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-slate-900">
          Unable to Load Inspection
        </h2>
        <p className="mt-1.5 text-sm text-slate-500">{error}</p>
        <div className="mt-6 flex items-center justify-center gap-3">
          <Link
            to="/inspections"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Back to History</span>
          </Link>
          <button
            type="button"
            onClick={loadInspection}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            <RefreshCw className="h-4 w-4" />
            <span>Retry</span>
          </button>
        </div>
      </div>
    );
  }

  if (!inspection) {
    return null;
  }

  const detections = Array.isArray(inspection.detections)
    ? inspection.detections
    : [];
  const totalDefects = Number(
    inspection.total_defects ?? inspection.defect_count ?? detections.length ?? 0
  );
  const originalUrl = resolveStorageUrl(
    inspection.original_image_url ||
      inspection.original_image ||
      inspection.image_url ||
      inspection.image_path
  );
  const annotatedUrl = resolveStorageUrl(
    inspection.annotated_image_url ||
      inspection.annotated_image ||
      inspection.result_image_url ||
      inspection.annotated_path ||
      originalUrl
  );

  return (
    <div className="space-y-6">
      {/* Header Actions */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3">
          <Link
            to="/inspections"
            aria-label="Back to history"
            className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 shadow-sm transition-colors hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <h2 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              {inspection.filename || inspection.image_name || `Inspection #${id}`}
            </h2>
            <p className="text-xs text-slate-500">
              Inspection ID: <span className="font-mono">{id}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            to="/inspect"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 shadow-sm transition-colors hover:bg-slate-50"
          >
            <Plus className="h-4 w-4" />
            <span>New Inspection</span>
          </Link>
          <button
            type="button"
            onClick={handleDownloadReport}
            disabled={downloading}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700 disabled:opacity-60"
          >
            {downloading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Generating PDF...</span>
              </>
            ) : (
              <>
                <Download className="h-4 w-4" />
                <span>Download PDF Report</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Summary Card */}
      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Total Defects
          </p>
          <div className="mt-2 flex items-center gap-2">
            {totalDefects > 0 ? (
              <ShieldAlert className="h-5 w-5 text-red-600" />
            ) : (
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            )}
            <span
              className={`text-2xl font-bold ${
                totalDefects > 0 ? 'text-red-600' : 'text-emerald-600'
              }`}
            >
              {totalDefects}
            </span>
          </div>
        </div>

        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Inspection Status
          </p>
          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            <Badge status={inspection.status || 'completed'} />
            <Badge
              status={totalDefects > 0 ? 'defective' : 'clean'}
              label={totalDefects > 0 ? 'Defective' : 'Clean'}
            />
          </div>
        </div>

        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Model Version
          </p>
          <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Cpu className="h-4 w-4 text-blue-600" />
            <span>
              {inspection.model_version || inspection.model_name || 'VisionGuard v1.0'}
            </span>
          </div>
          {inspection.confidence_threshold !== undefined && (
            <p className="mt-0.5 text-xs text-slate-500">
              Threshold: {formatConfidence(inspection.confidence_threshold)}
            </p>
          )}
        </div>

        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Timestamp
          </p>
          <p className="mt-2 text-sm font-semibold text-slate-900">
            {formatDate(inspection.created_at || inspection.timestamp)}
          </p>
          {inspection.processing_time_ms !== undefined && (
            <p className="mt-0.5 text-xs text-slate-500">
              Inference: {Math.round(inspection.processing_time_ms)} ms
            </p>
          )}
        </div>
      </div>

      {/* Side-by-side Image Comparison */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ImagePanel
          title="Original Image"
          src={originalUrl}
          alt="Original industrial sample"
          onZoom={(src, title) => setZoomImage({ src, title })}
        />
        <ImagePanel
          title="AI Annotated Output"
          src={annotatedUrl}
          alt="Annotated defect detection output"
          onZoom={(src, title) => setZoomImage({ src, title })}
        />
      </div>

      {/* Detections Table or No-Defects Banner */}
      {detections.length === 0 ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-6 shadow-sm">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-emerald-600" />
            <div>
              <h3 className="text-base font-semibold text-emerald-900">
                No defects detected
              </h3>
              <p className="mt-1 text-sm text-emerald-800">
                This sample passed automated AI screening with zero bounding boxes above the active confidence threshold.
              </p>
              <p className="mt-2 text-xs text-emerald-700/90">
                Disclaimer: Automated vision screening is designed to assist quality assurance workflows and should be combined with standard manual QA verification for safety-critical components.
              </p>
            </div>
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm">
          <div className="border-b border-slate-100 px-6 py-4">
            <h3 className="text-base font-semibold text-slate-900">
              Detected Defects ({detections.length})
            </h3>
            <p className="text-xs text-slate-500">
              Classification labels, confidence scores, and pixel bounding coordinates
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3.5">#</th>
                  <th className="px-6 py-3.5">Defect Class</th>
                  <th className="px-6 py-3.5">Confidence</th>
                  <th className="px-6 py-3.5">Bounding Box</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {detections.map((det, idx) => {
                  const className =
                    det.class_name ||
                    det.defect_class ||
                    det.label ||
                    det.class ||
                    'Defect';
                  const conf = det.confidence ?? det.score ?? 0;
                  const confPct = Number(conf) <= 1 ? Number(conf) * 100 : Number(conf);

                  return (
                    <tr key={det.id || idx} className="hover:bg-slate-50">
                      <td className="whitespace-nowrap px-6 py-4 font-mono text-xs text-slate-500">
                        #{idx + 1}
                      </td>
                      <td className="whitespace-nowrap px-6 py-4 font-semibold capitalize text-slate-900">
                        {String(className).replace(/_/g, ' ')}
                      </td>
                      <td className="whitespace-nowrap px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-200">
                            <div
                              className="h-full rounded-full bg-blue-600"
                              style={{
                                width: `${Math.min(100, Math.max(0, confPct))}%`,
                              }}
                            />
                          </div>
                          <span className="font-mono text-xs font-semibold text-slate-700">
                            {formatConfidence(conf)}
                          </span>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-6 py-4 font-mono text-xs text-slate-600">
                        {formatBoundingBox(det.bbox || det.bounding_box || det.box)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Zoom Modal */}
      <Modal
        isOpen={Boolean(zoomImage)}
        onClose={() => setZoomImage(null)}
        title={zoomImage?.title || 'Image Preview'}
        size="xl"
      >
        {zoomImage && (
          <div className="flex max-h-[75vh] items-center justify-center overflow-auto rounded-lg bg-slate-950 p-2">
            <img
              src={zoomImage.src}
              alt={zoomImage.title}
              className="max-h-[70vh] w-auto object-contain"
            />
          </div>
        )}
      </Modal>
    </div>
  );
}
