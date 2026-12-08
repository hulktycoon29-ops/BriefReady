export type AnalysisCategoryId = "confirmed" | "unclear" | "missing";

export interface SampleRequest {
  id: string;
  label: string;
  tag: string;
  text: string;
}

export interface AnalysisCategory {
  id: AnalysisCategoryId;
  title: string;
  summary: string;
  example: string;
}
