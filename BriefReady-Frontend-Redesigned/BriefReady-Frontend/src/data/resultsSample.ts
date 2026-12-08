import type { ProjectAnalysisResponse } from "@/types/results";

/**
 * TEMPORARY MOCK DATA ONLY
 * Used to preview the Results Dashboard before connecting the backend API.
 * Illustrative sample questions and requirements will be replaced dynamically
 * by the AI model response from the backend.
 */

export const MOCK_ORIGINAL_REQUEST =
  "Build a modern website for my clothing business quickly. It should have product pages and a contact section.";

export const MOCK_INITIAL_ANALYSIS: ProjectAnalysisResponse = {
  projectDomain: "Web Design",
  confirmed: [
    {
      id: "conf-clothing-site",
      title: "Clothing business website",
      supportingPhrase: "website for my clothing business",
      sourceLabel: "Original request",
    },
    {
      id: "conf-product-pages",
      title: "Product pages",
      supportingPhrase: "It should have product pages",
      sourceLabel: "Original request",
    },
    {
      id: "conf-contact-section",
      title: "Contact section",
      supportingPhrase: "and a contact section",
      sourceLabel: "Original request",
    },
  ],
  unclear: [
    {
      id: "unc-design-style",
      title: 'Design style – "modern"',
      supportingPhrase: "modern",
      reason:
        '"Modern" is subjective and can mean minimalist editorial, bold streetwear, luxury lookbook, or classic retail. Visual direction needs clarification.',
    },
    {
      id: "unc-deadline",
      title: 'Deadline – "quickly"',
      supportingPhrase: "quickly",
      reason:
        '"Quickly" does not provide a target launch date or timeframe (e.g., 2 weeks vs. 2 months), which directly impacts scope and scheduling.',
    },
  ],
  missing: [
    {
      id: "miss-pages",
      title: "Number of pages",
      explanation:
        "No total page count or site map is specified beyond product pages and a contact section (e.g., Home, About, Sizing Guide, FAQ).",
    },
    {
      id: "miss-payments",
      title: "Online payment functionality",
      explanation:
        "The request does not state whether customers should purchase items directly online (checkout and payments) or only browse a catalog.",
    },
    {
      id: "miss-content",
      title: "Content and image responsibilities",
      explanation:
        "It is not specified who will provide product photography, garment descriptions, brand copy, and logo assets.",
    },
  ],
  questions: [
    {
      id: "sample-q-1",
      priority: 1,
      category: "Scope",
      question: "How many pages should the website have?",
      placeholder: "e.g. 5 pages: Home, Shop, Product Details, About Us, Contact",
    },
    {
      id: "sample-q-2",
      priority: 2,
      category: "Features",
      question: "Do you require online payment functionality?",
      placeholder: "e.g. Yes, online checkout with cards (or No, catalog only)",
    },
    {
      id: "sample-q-3",
      priority: 3,
      category: "Content",
      question: "Will you provide product images and descriptions?",
      placeholder: "e.g. Yes, we have photos and product text ready to share",
    },
    {
      id: "sample-q-4",
      priority: 4,
      category: "Design",
      question: "What design style do you prefer?",
      placeholder: "e.g. Minimalist editorial lookbook with warm neutral tones",
    },
    {
      id: "sample-q-5",
      priority: 5,
      category: "Timeline",
      question: "What is your expected deadline?",
      placeholder: "e.g. Launch within 4 weeks before our autumn collection drop",
    },
  ],
  brief: {
    projectOverview:
      "Design and build a website for a clothing business featuring product pages and a contact section.",
    projectDomain: "Web Design",
    pages: "Product pages, Contact section (total page count: To be confirmed)",
    features: "Product pages, Contact section (online payments: To be confirmed)",
    designPreferences: "To be confirmed",
    timeline: "To be confirmed",
    contentResponsibilities: "To be confirmed",
  },
  deliverables: [
    "Clothing business website architecture & responsive layout",
    "Product pages layout and showcase template",
    "Contact section with inquiry details",
  ],
};
