const API_BASE = import.meta.env.VITE_API_URL || '';

export interface PartialRead {
  text: string;
  confidence: number;
  raw_text?: string;
  frame_index?: number;
}

export interface Candidate {
  text: string;
  count: number;
  avg_confidence: number;
  weighted_score: number;
}

export interface ProcessingResult {
  success: boolean;
  final_number: string;
  display_number: string;
  confidence: number;
  confidence_label: 'High' | 'Medium' | 'Low';
  review_recommended: boolean;
  candidates: Candidate[];
  partials: PartialRead[];
  debug_frames: string[];
  error?: string;
}

export async function processVideo(file: File): Promise<ProcessingResult> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE}/api/process-video`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({detail: 'Processing failed'}));
    throw new Error(error.detail || 'Processing failed');
  }

  return response.json();
}

export async function healthCheck(): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE}/health`);
    return response.ok;
  } catch {
    return false;
  }
}
