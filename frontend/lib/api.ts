export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function getJSON<T>(path: string): Promise<T> {
  const r = await fetch(`${API}${path}`, { cache: "no-store" });
  if (!r.ok) throw new Error(`API ${path} failed (${r.status})`);
  return r.json();
}

export type Auc = Record<string, Record<string, { roc_auc: number; pr_auc: number }>>;
export interface Overview {
  dataset: { total: number; normal: number; attack: number; unlabelled: number };
  features: number; feature_names: string[];
  split: { train: number; validation: number; test_normal: number; test_attack: number };
  auc: Auc;
  sigma: { rules_runnable: number; rules_skipped: number; false_alarm_rate: number; attack_event_recall: number };
  sources: string[];
}
export interface Mitre { id: string; name: string; url: string | null }
export interface ReplayEvent {
  n: number; t: string; name: string; source: string; region: string; result: string; user: string;
  attack: boolean; tech: string; ep: number; sIF: number; sAE: number; sigma: boolean;
  if1: boolean; if5: boolean; ae1: boolean; ae5: boolean; reasonIF: string; reasonAE: string;
}
export interface Episode { id: number; tech: string; start: number; end: number; n: number; mitre: Mitre }
export interface Replay {
  composite_notice: string; events: ReplayEvent[]; episodes: Episode[];
  thresholds: { if1: number; if5: number; ae1: number; ae5: number };
}
export interface Evidence {
  results: any;
  roc: Record<string, { fpr: number[]; tpr: number[]; auc: number }>;
  score_hist: Record<string, { edges: number[]; normal: number[]; attack: number[] }>;
  per_technique: Record<string, any[]>;
  leave_one_source_out: any[];
  explain_summary: any[]; explain_by_technique: any[];
  global_importance: { features: string[]; iforest_shap_attack: number[]; ae_error_attack: number[]; ae_error_normal: number[]; note: string };
  mitre: Record<string, Mitre>;
}
export interface UploadAlert {
  id: number; time: string; user: string; name: string; source: string; region: string; ip: string; result: string;
  ratio: number; alert: boolean; sigma: string; reason: string;
  features: { feature: string; meaning: string; share: number }[];
}
export interface UploadResult {
  file: string; detector: string; budget: number;
  summary: { events_total: number; events_baseline: number; events_calibration: number; events_scored: number; alerts: number; sigma_alerts: number; threshold: number; rules_supported: number; rules_unsupported: number };
  alerts: UploadAlert[]; series: { t: string; ratio: number; alert: boolean; name: string }[];
  importance: { feature: string; share: number }[];
  stats: { top_events: { name: string; count: number }[]; top_services: { name: string; count: number }[]; failed: number; users: number; first: string; last: string };
}
export interface Limits {
  limits: { title: string; body: string }[]; demonstrates: string[]; does_not_establish: string[]; future: string[];
}

export function uploadFile(file: File | null, sample: string | null, detector: string, budget: number,
                           onProgress: (p: number) => void): Promise<UploadResult> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const fd = new FormData();
    if (file) fd.append("file", file);
    fd.append("detector", detector);
    fd.append("budget", String(budget));
    xhr.open("POST", sample ? `${API}/api/upload/sample/${sample}` : `${API}/api/upload`);
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
    xhr.onload = () => {
      let body: any = null;
      try { body = JSON.parse(xhr.responseText); } catch { /* ignore */ }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body);
      else reject(new Error(body?.detail ?? `Upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Cannot reach the SENTINEL API. Is the backend running on port 8000?"));
    xhr.send(fd);
  });
}
