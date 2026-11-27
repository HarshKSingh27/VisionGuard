import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDropzone } from 'react-dropzone';
import {
  AlertCircle,
  ImagePlus,
  Loader2,
  ScanSearch,
  SlidersHorizontal,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { inspectionAPI } from '../services/api';
import { extractErrorMessage, formatFileSize } from '../utils/formatters';

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

export default function InspectionPage() {
  const navigate = useNavigate();

  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [confidence, setConfidence] = useState(0.25);
  const [submitting, setSubmitting] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState('');

  // Clean up object URL when preview changes or component unmounts
  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const onDrop = useCallback((acceptedFiles, fileRejections) => {
    setError('');

    if (fileRejections && fileRejections.length > 0) {
      const firstRejection = fileRejections[0];
      const reason =
        firstRejection?.errors?.[0]?.message ||
        'Invalid file selected. Please upload an image under 20 MB.';
      setError(reason);
      toast.error(reason);
      return;
    }

    if (acceptedFiles && acceptedFiles.length > 0) {
      const file = acceptedFiles[0];
      const url = URL.createObjectURL(file);
      setSelectedFile(file);
      setPreviewUrl(url);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/png': ['.png'],
      'image/webp': ['.webp'],
    },
    maxFiles: 1,
    maxSize: MAX_FILE_SIZE_BYTES,
    disabled: submitting,
  });

  const handleClearFile = () => {
    setSelectedFile(null);
    setPreviewUrl(null);
    setError('');
    setUploadProgress(0);
  };

  const handleRunInspection = async () => {
    if (!selectedFile) {
      const msg = 'Please select or drop an image before running inspection.';
      setError(msg);
      toast.error(msg);
      return;
    }

    setError('');
    setSubmitting(true);
    setUploadProgress(0);

    try {
      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('confidence_threshold', String(confidence));

      const result = await inspectionAPI.create(formData, (progressEvent) => {
        if (progressEvent.total) {
          const pct = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          setUploadProgress(pct);
        }
      });

      const createdId =
        result?.id || result?.inspection?.id || result?.inspection_id;

      if (!createdId) {
        throw new Error('Inspection completed, but no inspection ID was returned.');
      }

      toast.success('Inspection completed successfully!');
      navigate(`/inspections/${createdId}`);
    } catch (err) {
      const msg = extractErrorMessage(
        err,
        'Failed to analyze image. Please try again.'
      );
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">
          Run AI Defect Inspection
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Upload an industrial component or surface image to detect anomalies and generate an annotated report.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Dropzone & Preview Area */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm lg:col-span-2">
          {!selectedFile ? (
            <div
              {...getRootProps()}
              className={`flex min-h-[320px] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
                isDragActive
                  ? 'border-blue-500 bg-blue-50/70'
                  : 'border-slate-300 bg-slate-50/60 hover:border-blue-400 hover:bg-blue-50/30'
              }`}
            >
              <input {...getInputProps()} aria-label="Upload inspection image" />
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 ring-1 ring-blue-100">
                <UploadCloud className="h-8 w-8" />
              </div>
              <p className="text-base font-semibold text-slate-900">
                {isDragActive
                  ? 'Drop image here to inspect'
                  : 'Drag & drop inspection image'}
              </p>
              <p className="mt-1.5 text-sm text-slate-500">
                or{' '}
                <span className="font-semibold text-blue-600">
                  browse from your device
                </span>
              </p>
              <p className="mt-4 text-xs text-slate-400">
                Supports PNG, JPG, JPEG, WEBP, BMP up to 20 MB
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
                <img
                  src={previewUrl}
                  alt={selectedFile.name}
                  className="mx-auto max-h-[380px] w-full object-contain"
                />

                {submitting && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/75 text-white backdrop-blur-sm">
                    <Loader2 className="h-10 w-10 animate-spin text-cyan-400" />
                    <p className="mt-3 text-base font-semibold">
                      Analyzing image...
                    </p>
                    <p className="mt-1 text-xs text-slate-300">
                      {uploadProgress < 100
                        ? `Uploading sample (${uploadProgress}%)`
                        : 'Running AI defect detection inference'}
                    </p>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-slate-900">
                    {selectedFile.name}
                  </p>
                  <p className="text-xs text-slate-500">
                    {formatFileSize(selectedFile.size)} • {selectedFile.type || 'Image'}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <div {...getRootProps()}>
                    <input {...getInputProps()} />
                    <button
                      type="button"
                      disabled={submitting}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                    >
                      <ImagePlus className="h-3.5 w-3.5" />
                      <span>Replace</span>
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={handleClearFile}
                    disabled={submitting}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-100 disabled:opacity-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Remove</span>
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Parameters & Action Panel */}
        <div className="flex flex-col justify-between rounded-xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <div className="space-y-6">
            <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                <SlidersHorizontal className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Detection Settings
                </h3>
                <p className="text-xs text-slate-500">
                  Tune model sensitivity
                </p>
              </div>
            </div>

            <div>
              <div className="mb-2 flex items-center justify-between">
                <label
                  htmlFor="confidence-slider"
                  className="text-sm font-medium text-slate-700"
                >
                  Confidence Threshold
                </label>
                <span className="rounded-md bg-blue-50 px-2 py-0.5 font-mono text-xs font-bold text-blue-700">
                  {Math.round(confidence * 100)}% ({confidence.toFixed(2)})
                </span>
              </div>

              <input
                id="confidence-slider"
                type="range"
                min="0.1"
                max="0.9"
                step="0.05"
                value={confidence}
                disabled={submitting}
                onChange={(e) => setConfidence(parseFloat(e.target.value))}
                className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-blue-600"
              />

              <div className="mt-1.5 flex justify-between text-[11px] text-slate-400">
                <span>0.10 (High Recall)</span>
                <span>0.50</span>
                <span>0.90 (Strict)</span>
              </div>

              <p className="mt-3 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">
                Lower thresholds surface subtle anomalies; higher thresholds reduce false positives by requiring stronger model confidence.
              </p>
            </div>
          </div>

          <div className="mt-6 border-t border-slate-100 pt-5">
            <button
              type="button"
              onClick={handleRunInspection}
              disabled={!selectedFile || submitting}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Analyzing image...</span>
                </>
              ) : (
                <>
                  <ScanSearch className="h-4 w-4" />
                  <span>Run Inspection</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
