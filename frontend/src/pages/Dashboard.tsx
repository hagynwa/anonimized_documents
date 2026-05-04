import { useEffect, useRef, useState } from "react";
import { supabase } from "../lib/supabase";
import { listJobs, getJob, type Job } from "../lib/api";
import Navbar from "../components/Navbar";
import FileUpload from "../components/FileUpload";
import JobList from "../components/JobList";

const POLL_INTERVAL = 3000;

export default function Dashboard() {
  const [email, setEmail] = useState<string>();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => setEmail(data.user?.email));
    fetchJobs();
  }, []);

  // Poll active jobs every 3 seconds
  useEffect(() => {
    const active = jobs.filter((j) => j.status === "pending" || j.status === "processing");
    if (active.length > 0) {
      pollRef.current = setInterval(pollActiveJobs, POLL_INTERVAL);
    }
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [jobs]);

  async function fetchJobs() {
    try {
      const { data } = await listJobs();
      setJobs(data);
    } finally {
      setLoading(false);
    }
  }

  async function pollActiveJobs() {
    const active = jobs.filter((j) => j.status === "pending" || j.status === "processing");
    if (!active.length) {
      if (pollRef.current) clearInterval(pollRef.current);
      return;
    }

    const updated = await Promise.all(active.map((j) => getJob(j.id).then((r) => r.data)));
    setJobs((prev) =>
      prev.map((j) => {
        const u = updated.find((u) => u.id === j.id);
        return u ?? j;
      })
    );
  }

  function handleJobsCreated(newJobs: Job[]) {
    setJobs((prev) => [...newJobs, ...prev]);
  }

  const stats = {
    total: jobs.length,
    done: jobs.filter((j) => j.status === "done").length,
    piiRedacted: jobs.reduce((sum, j) => sum + (j.pii_count ?? 0), 0),
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar email={email} />

      <main className="mx-auto max-w-4xl px-4 py-8 space-y-8">
        {/* Stats bar */}
        {stats.total > 0 && (
          <div className="grid grid-cols-3 gap-4">
            {[
              { label: "Total documents", value: stats.total },
              { label: "Completed", value: stats.done },
              { label: "PII items redacted", value: stats.piiRedacted },
            ].map((stat) => (
              <div key={stat.label} className="card p-4 text-center">
                <p className="text-2xl font-bold text-brand-600">{stat.value}</p>
                <p className="text-xs text-gray-500 mt-0.5">{stat.label}</p>
              </div>
            ))}
          </div>
        )}

        {/* Upload section */}
        <section>
          <div className="mb-4 flex items-center gap-2">
            <h2 className="text-lg font-semibold text-gray-800">Upload documents</h2>
            <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-600">
              PDF · DOCX · DOC
            </span>
          </div>
          <FileUpload onJobsCreated={handleJobsCreated} />
        </section>

        {/* Jobs section */}
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-gray-800">Your documents</h2>
            {jobs.some((j) => j.status === "pending" || j.status === "processing") && (
              <span className="flex items-center gap-1.5 text-xs text-blue-600">
                <span className="h-2 w-2 animate-pulse rounded-full bg-blue-500" />
                Processing…
              </span>
            )}
          </div>

          {loading ? (
            <div className="flex justify-center py-12">
              <div className="h-7 w-7 animate-spin rounded-full border-4 border-brand-500 border-t-transparent" />
            </div>
          ) : (
            <JobList jobs={jobs} onJobsUpdated={setJobs} />
          )}
        </section>
      </main>
    </div>
  );
}
