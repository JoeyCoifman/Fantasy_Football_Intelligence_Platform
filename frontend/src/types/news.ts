import type { AIAdvisorResponse } from "@/types/ai-advisor";

export type NewsItem = {
  title: string;
  link: string;
  source: string;
  published_at: string | null;
  summary: string | null;
};

export type NewsDigestResponse = {
  items: NewsItem[];
  ai_digest: AIAdvisorResponse | null;
  ai_status: string;
  fetched_at: string;
  cache_ttl_seconds: number;
};
