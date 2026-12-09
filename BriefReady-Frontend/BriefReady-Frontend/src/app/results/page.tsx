import type { Metadata } from "next";
import { ResultsDashboard } from "@/components/results/ResultsDashboard";

export const metadata: Metadata = {
  title: "BriefReady",
  description:
    "Review confirmed, unclear, and missing requirements, edit the project brief, and clarify open client questions.",
};

export default function ResultsPage() {
  return <ResultsDashboard />;
}
