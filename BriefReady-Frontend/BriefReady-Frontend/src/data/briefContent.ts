import type { AnalysisCategory, SampleRequest } from "@/types/brief";

export const SAMPLE_REQUESTS: SampleRequest[] = [
  {
    id: "saas-redesign",
    label: "SaaS Marketing Site",
    tag: "Web Redesign",
    text: "Hi team, we want to redesign our B2B SaaS website before our Series A announcement in 6 weeks. We need a new homepage, pricing page, and 3 case study templates built in Next.js. Budget is around $12k-$15k, and our brand colors are navy and slate. We're not totally sure yet whether we'll keep our existing blog on WordPress or migrate it.",
  },
  {
    id: "fitness-app",
    label: "Habit Tracker App",
    tag: "Mobile MVP",
    text: "Looking for someone to build a sleek daily habit and workout tracker app for busy professionals. Should have reminders, streak tracking, and maybe some AI coaching tips? We'd like it on iOS first, possibly Android later. Let us know how fast you can launch and what this typically costs.",
  },
  {
    id: "client-portal",
    label: "Agency Client Portal",
    tag: "Web App",
    text: "Our creative agency needs a lightweight portal where clients can log in, view project milestones, download invoices, and approve deliverables. We currently manage everything over email and spreadsheets. About 40 active clients will use it. Needs role-based access for our account managers, though we haven't decided on billing integration yet.",
  },
];

export const ANALYSIS_CATEGORIES: AnalysisCategory[] = [
  {
    id: "confirmed",
    title: "Confirmed",
    summary:
      "Clear requirements, goals, deliverables, or constraints directly stated in the client's message.",
    example: "e.g. Target launch in 6 weeks, $12k–$15k budget",
  },
  {
    id: "unclear",
    title: "Unclear",
    summary:
      "Vague phrases, open options, or assumptions that need quick clarification before scoping.",
    example: "e.g. \"Maybe AI coaching tips\" or unsure on blog migration",
  },
  {
    id: "missing",
    title: "Missing",
    summary:
      "Essential project details left out completely, such as timeline, budget, success metrics, or stakeholders.",
    example: "e.g. No target launch date or decision-maker specified",
  },
];
