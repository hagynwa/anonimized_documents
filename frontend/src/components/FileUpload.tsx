import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { uploadFile, uploadBatch, type Job } from "../lib/api";

interface FileUploadProps {
  onJobsCreated: (jobs: Job[]) => void;
}

interface FileWithProgress {
  file: File;
  progress: number;
  error?: string;
}

const ACCEPTED = {
  "application/pdf": [".pdf"],
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  "application/msword": [".doc"],
};

export default function FileUpload({ onJobsCreated }: FileUploadProps) {
  const [queue, setQueue] = useState<FileWithProgress[]>([]);
  const [uploading, setUploading] = useState(false);

  const onDrop = useCallback((accepted: File[]) => {
    setQueue((prev) => [
      ...prev,
      ...accepted.map((f) => ({ file: f, progress: 0 })),
    ]);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED,
    maxSize: 50 * 1024 * 1024,
    multiple: true,
  });

  function removeFile(index: number) {
    setQueue((q) => q.filter((_, i) => i !== index));
  }

  async function handleUpload() {
    if (!queue.length || uploading) return;
    setUploading(true);

    try {
      if (queue.length === 1) {
        const { file } = queue[0];
        const { data: job } = await uploadFile(file, (pct) =>
          setQueue((q) => q.map((item, i) => (i === 0 ? { ...item, progress: pct } : item)))
        );
        onJobsCreated([job]);
      } else {
        const files = queue.map((q) => q.file);
        const { data } = await uploadBatch(files, (pct) =>
          setQueue((q) => q.map((item) => ({ ...item, progress: pct })))
        );
        onJobsCreated(data.jobs);
      }
      setQueue([]);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Upload failed";
      setQueue((q) => q.map((item) => ({ ...item, error: msg })));
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Drop zone */}
      <div
        {...getRootProps()}
        className={`cursor-pointer rounded-xl border-2 border-dashed p-10 text-center transition-colors
          ${isDragActive
            ? "border-brand-500 bg-brand-50"
            : "border-gray-300 bg-white hover:border-brand-400 hover:bg-gray-50"
          }`}
      >
        <input {...getInputProps()} />
        <div className="flex flex-col items-center gap-3">
          <div className={`rounded-full p-3 ${isDragActive ? "bg-brand-100" : "bg-gray-100"}`}>
            <svg className={`h-8 w-8 ${isDragActive ? "text-brand-600" : "text-gray-400"}`}
              fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
            </svg>
          </div>
          {isDragActive ? (
            <p className="text-sm font-medium text-brand-600">Drop files here…</p>
          ) : (
            <>
              <p className="text-sm font-medium text-gray-700">
                Drag & drop files here, or{" "}
                <span className="text-brand-600">browse</span>
              </p>
              <p className="text-xs text-gray-400">PDF, DOCX, DOC · Max 50 MB · Batch supported</p>
            </>
          )}
        </div>
      </div>

      {/* File queue */}
      {queue.length > 0 && (
        <ul className="space-y-2">
          {queue.map((item, i) => (
            <li key={i} className="flex items-center gap-3 rounded-lg border border-gray-200 bg-white p-3">
              <FileIcon ext={item.file.name.split(".").pop() ?? ""} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-gray-800" dir="auto">
                  {item.file.name}
                </p>
                <p className="text-xs text-gray-400">{formatBytes(item.file.size)}</p>
                {item.error && <p className="text-xs text-red-600">{item.error}</p>}
                {uploading && item.progress > 0 && item.progress < 100 && (
                  <div className="mt-1 h-1.5 w-full rounded-full bg-gray-200">
                    <div
                      className="h-1.5 rounded-full bg-brand-500 transition-all"
                      style={{ width: `${item.progress}%` }}
                    />
                  </div>
                )}
              </div>
              {!uploading && (
                <button onClick={() => removeFile(i)} className="text-gray-400 hover:text-red-500">
                  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {queue.length > 0 && (
        <button onClick={handleUpload} disabled={uploading} className="btn-primary w-full justify-center py-2.5">
          {uploading ? (
            <>
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
              Uploading…
            </>
          ) : (
            <>
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              Anonymize {queue.length} file{queue.length > 1 ? "s" : ""}
            </>
          )}
        </button>
      )}
    </div>
  );
}

function FileIcon({ ext }: { ext: string }) {
  const colors: Record<string, string> = {
    pdf: "bg-red-100 text-red-600",
    docx: "bg-blue-100 text-blue-600",
    doc: "bg-blue-100 text-blue-600",
  };
  return (
    <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-xs font-bold uppercase ${colors[ext] ?? "bg-gray-100 text-gray-500"}`}>
      {ext}
    </div>
  );
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}
