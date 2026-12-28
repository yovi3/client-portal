// Shared display formatting helpers: safe ISO date parsing, locale number/size
// formatting, middle truncation for filenames, and grapheme-safe user initials.

const HAS_ZONE = /([Zz]|[+-]\d{2}:?\d{2})$/;
const NAME_SUFFIXES = new Set(["jr", "sr", "ii", "iii", "iv", "v", "phd", "md", "esq"]);
const HAS_LETTER_OR_DIGIT = /[\p{L}\p{N}]/u;
const numberFmt = new Intl.NumberFormat();
const decimalFmt = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const graphemeSegmenter =
  typeof Intl !== "undefined" && Intl.Segmenter
    ? new Intl.Segmenter(undefined, { granularity: "grapheme" })
    : null;

function firstGrapheme(str) {
  if (!str) return "";
  if (graphemeSegmenter) {
    for (const { segment } of graphemeSegmenter.segment(str)) return segment;
  }
  return [...str][0] || "";
}

// Parse an ISO timestamp safely: handles Z, +HH:MM, -HH:MM, and naive UTC strings
// from SQLite. Returns null for invalid dates or 1970 epoch placeholders.
export function parseIsoDate(iso) {
  if (!iso || typeof iso !== "string") return null;
  const normalized = HAS_ZONE.test(iso) ? iso : `${iso}Z`;
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime()) || d.getUTCFullYear() <= 1970) return null;
  return d;
}

export function formatCount(n) {
  if (typeof n !== "number" || !Number.isFinite(n)) return "0";
  return numberFmt.format(n);
}

export function formatBytes(n) {
  if (typeof n !== "number" || !Number.isFinite(n) || n <= 0) return "0 B";
  if (n < 1024) return `${Math.round(n)} B`;
  if (n < 1024 * 1024) return `${numberFmt.format(Math.round(n / 1024))} KB`;
  if (n < 1024 * 1024 * 1024) return `${decimalFmt.format(n / (1024 * 1024))} MB`;
  return `${decimalFmt.format(n / (1024 * 1024 * 1024))} GB`;
}

// Keep the file extension and trailing version visible when filenames are long.
export function middleTruncate(name, maxLen = 34) {
  if (!name || name.length <= maxLen) return name || "";
  const dot = name.lastIndexOf(".");
  const hasExt = dot > 0 && dot >= name.length - 8;
  const tailLen = hasExt ? Math.min(Math.max(name.length - dot + 6, 10), Math.floor(maxLen / 2)) : Math.floor(maxLen * 0.38);
  const headLen = Math.max(6, maxLen - tailLen - 1);
  return `${name.slice(0, headLen).trimEnd()}…${name.slice(name.length - tailLen).trimStart()}`;
}

// Grapheme-safe initials: never splits emoji surrogate pairs, ignores leading emoji
// prefixes when name words exist, and skips generational suffixes (Jr, III, etc.).
export function getInitials(name) {
  const words = (name || "").trim().split(/\s+/).filter(Boolean);
  if (!words.length) return "?";
  const textWords = words.filter((w) => HAS_LETTER_OR_DIGIT.test(w));
  const pool = textWords.length ? textWords : words;
  const cleaned =
    pool.length > 1 && NAME_SUFFIXES.has(pool[pool.length - 1].replace(/\./g, "").toLowerCase())
      ? pool.slice(0, -1)
      : pool;
  if (cleaned.length === 1) return firstGrapheme(cleaned[0]).toLocaleUpperCase();
  const first = firstGrapheme(cleaned[0]);
  const last = firstGrapheme(cleaned[cleaned.length - 1]);
  return `${first}${last}`.toLocaleUpperCase();
}
