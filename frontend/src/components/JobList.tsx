import { useEffect, useState } from "react";
import { deleteJob, getDownloadUrl, type Job } from "../lib/api";

interface JobListProps {
  jobs: Job[];
  onJobsUpdated: (jobs: Job[]) => void;
}

const STATUS_CONFIG = {
  pending:    { label: "Pending",    color: "bg-yellow-100 text-yellow-700",  dot: "bg-yellow-400" },
  processing: { label: "Processing", color: "bg-blue-100 text-blue-700",     dot: "bg-blue-500 animate-pulse" },
  done:       { label: "Done",       color: "bg-green-100 text-green-700",   dot: "bg-green-500" },
  error:      { label: "Error",      color: "bg-red-100 text-red-700",       dot: "bg-red-500" },
} as const;

export default function JobList({ jobs, onJobsUpdated }: JobListProps) {
  const [downloading, setDownloading] = useState<Set<string>>(new Set());
  const [deleting, setDeleting] = useState<Set<string>>(new Set());

  async function handleDownload(job: Job) {
    setDownloading((s) => new Set(s).add(job.id));
    try {
      const { data } = await getDownloadUrl(job.id);
      const link = document.createElement("a");
      link.href = data.download_url;
      link.download = data.filename;
      link.click();
    } finally {
      setDownloading((s) => { const next = new Set(s); next.delete(job.id); return next; });
    }
  }

  async function handleDelete(job: Job) {
    setDeleting((s) => new Set(s).add(job.id));
    try {
      await deleteJob(job.id);
      onJobsUpdated(jobs.filter((j) => j.id !== job.id));
    } finally {
      setDeleting((s) => { const next = new Set(s); next.delete(job.id); return next; });
    }
  }

  if (!jobs.length) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-gray-200 py-16 text-center">
        <svg className="mb-3 h-10 w-10 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
            d="M9 13h6m-3-3v6m5 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        <p className="text-sm font-medium text-gray-400">No documents yet</p>
        <p className="text-xs text-gray-300">Upload files above to anonymize them</p>
      </div>
    );
  }

  return (
    <ul className="space-y-3">
      {jobs.map((job) => {
        const cfg = STATUS_CONFIG[job.status] ?? STATUS_CONFIG.pending;
        return (
          <li key={job.id} className="card flex items-center gap-4 p-4">
            {/* File type badge */}
            <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-xs font-bold uppercase
              ${job.file_type === "pdf" ? "bg-red-100 text-red-600" : "bg-blue-100 text-blue-600"}`}>
              {job.file_type}
            </div>

            {/* Info */}
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-gray-800" dir="auto">
                {job.filename}
              </p>
              <div className="mt-0.5 flex items-center gap-3 text-xs text-gray-400">
                <span>{formatDate(job.created_at)}</span>
                {job.status === "done" && (
                  <span className="text-green-600 font-medium">
                    {job.pii_count} PII item{job.pii_count !== 1 ? "s" : ""} redacted
                  </span>
                )}
                {job.error_message && (
                  <span className="text-red-500 truncate max-w-xs" title={job.error_message}>
                    {job.error_message}
                  </span>
                )}
              </div>
            </div>

            {/* Status badge */}
            <span className={`hidden sm:inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${cfg.color}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
              {cfg.label}
            </span>

            {/* Actions */}
            <div className="flex items-center gap-2">
              {job.status === "done" && (
                <button
                  onClick={() => handleDownload(job)}
                  disabled={downloading.has(job.id)}
                  className="btn-primary py-1.5 text-xs"
                  title="Download redacted file"
                >
                  {downloading.has(job.id) ? (
                    <span className="h-3 w-3 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  ) : (
                    <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                        d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                    </svg>
                  )}
                  Download
                </button>
              )}
              <button
                onClick={() => handleDelete(job)}
                disabled={deleting.has(job.id) || job.status === "processing"}
                className="btn-secondary py-1.5 text-xs text-red-600 hover:bg-red-50 border-red-200"
                title="Delete"
              >
                {deleting.has(job.id) ? (
                  <span className="h-3 w-3 animate-spin rounded-full border-2 border-red-500 border-t-transparent" />
                ) : (
                  <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                      d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                )}
              </button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}
