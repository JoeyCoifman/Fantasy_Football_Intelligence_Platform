export function cleanAIText(
  value: string,
) {
  let text = value.trim();

  text = text.replace(
    /^The\s+(?:algorithm|model|numerical model|deterministic recommendation)\b[^.?!]*,\s*but\s+(?:I\s+)?(?:disagree|recommend|favor|favour|prefer|see)\s*(?:as|because|since|that)?\s*/i,
    "",
  );

  text = text.replace(
    /\bRecent fantasy production trend diverges from (?:the\s+)?(?:algorithm|model|numerical model|deterministic recommendation)(?:'s)? interpretation\b/gi,
    "Recent fantasy production trend changes the trade context",
  );

  text = text.replace(
    /\b(?:I\s+)?disagree\s+with\s+(?:the\s+)?(?:algorithm|model|numerical model|deterministic recommendation)(?:'s)?\s*/gi,
    "",
  );

  text = text.replace(
    /\b(?:the\s+)?(?:algorithm|numerical model|deterministic recommendation|model)(?:'s)?\s+(?:interpretation|view|recommendation|pick|take)\b/gi,
    "Fantasy IQ context",
  );

  text = text.replace(
    /\b(?:the\s+)?(?:algorithm|numerical model|deterministic recommendation)\b/gi,
    "Fantasy IQ context",
  );

  text = text.replace(/\s+/g, " ").trim();

  return text
    ? `${text[0]?.toUpperCase() ?? ""}${text.slice(1)}`
    : value;
}

export function cleanAITextList(
  items: string[],
) {
  return items.map(cleanAIText);
}
