import { useCallback, useEffect, useRef, useState } from "react";
import { getJob, startAnalyze, startExportAnalyze } from "../api";
import type { JobStatus } from "../types";

interface AnalyzeState {
  job: JobStatus | null;
  loading: boolean;
  error: string | null;
}

export function useAnalyze() {
  const [state, setState] = useState<AnalyzeState>({
    job: null,
    loading: false,
    error: null,
  });
  const timer = useRef<number | null>(null);

  const stop = useCallback(() => {
    if (timer.current !== null) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
  }, []);

  useEffect(() => stop, [stop]);

  const poll = useCallback(
    (jobId: string) => {
      const tick = async () => {
        try {
          const job = await getJob(jobId);
          setState((s) => ({ ...s, job }));
          if (job.status === "done" || job.status === "error") {
            setState((s) => ({ ...s, loading: false }));
            return;
          }
        } catch (err) {
          setState((s) => ({
            ...s,
            error: err instanceof Error ? err.message : "Polling failed",
            loading: false,
          }));
          return;
        }
        timer.current = window.setTimeout(tick, 1200);
      };
      void tick();
    },
    [],
  );

  const analyze = useCallback(
    async (profile: string) => {
      stop();
      setState({ job: null, loading: true, error: null });
      try {
        const job = await startAnalyze(profile);
        setState((s) => ({ ...s, job }));
        poll(job.job_id);
      } catch (err) {
        setState({
          job: null,
          loading: false,
          error: err instanceof Error ? err.message : "Something went wrong",
        });
      }
    },
    [poll, stop],
  );

  const analyzeExport = useCallback(
    async (file: File) => {
      stop();
      setState({ job: null, loading: true, error: null });
      try {
        const job = await startExportAnalyze(file);
        setState((s) => ({ ...s, job }));
        poll(job.job_id);
      } catch (err) {
        setState({
          job: null,
          loading: false,
          error: err instanceof Error ? err.message : "Something went wrong",
        });
      }
    },
    [poll, stop],
  );

  const reset = useCallback(() => {
    stop();
    setState({ job: null, loading: false, error: null });
  }, [stop]);

  return { ...state, analyze, analyzeExport, reset };
}
