import type { NewsDigestResponse } from "@/types/news";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

export class NewsApiError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NewsApiError";
  }
}

export async function fetchNewsDigest(
  signal?: AbortSignal,
) {
  if (!API_BASE_URL) {
    throw new NewsApiError(
      "The API address is not configured.",
    );
  }

  const response = await fetch(
    `${API_BASE_URL}/news/digest`,
    {
      cache: "no-store",
      signal,
    },
  );

  if (!response.ok) {
    throw new NewsApiError(
      response.statusText ||
        `News request failed with status ${response.status}.`,
    );
  }

  return (await response.json()) as NewsDigestResponse;
}
