const pinLabel = 'Vị trí đã ghim';
// Keep token matching in sync with the provider-label display rules in src/gsm/address_labels.py.
const plusCode = /(?<![\p{L}\p{N}_+])(?:[23456789CFGHJMPQRVWX]{2}){1,4}\+[23456789CFGHJMPQRVWX]{2,7}(?![\p{L}\p{N}_+])|(?<![\p{L}\p{N}_+])(?:[23456789CFGHJMPQRVWX]{2}0{6}|[23456789CFGHJMPQRVWX]{4}0{4}|[23456789CFGHJMPQRVWX]{6}0{2}|[23456789CFGHJMPQRVWX]{8})\+(?![\p{L}\p{N}_+])/giu;
const coordinates = /(?<![\p{L}\p{N}_./])([+-]?\d{1,3}\.\d+)\s*[,;]\s*([+-]?\d{1,3}\.\d+)(?![\p{L}\p{N}_/]|\.\d)/gu;
const addressIntro = /(?:(?:^|[^\p{L}\p{N}_])(?:tại|từ|đến|tới|ở|đón|ghim|số \d+,)|→)\s*(?:\(|\[)?$/iu;
const addressEnd = /^\s*[)\]]?\s*(?:[.!?](?!\d)|(?:[,;]\s*)?(?:đến|tới|đón tại|trả tại|tổng cước|giá)(?![\p{L}\p{N}_])|→|$)/iu;

function withoutMapTokens(text: string, embedded = false): string {
  const replacement = (offset: number, length: number, source: string) =>
    embedded && addressIntro.test(source.slice(0, offset)) && addressEnd.test(source.slice(offset + length)) ? pinLabel : '';
  const cleaned = text
    .replace(coordinates, (match: string, first: string, second: string, offset: number, source: string) => {
      const a = Math.abs(Number(first));
      const b = Math.abs(Number(second));
      return Math.min(a, b) <= 90 && Math.max(a, b) <= 180 ? replacement(offset, match.length, source) : match;
    })
    .replace(plusCode, (match: string, offset: number, source: string) =>
      /^\d+\+\d+$/u.test(match) && match.indexOf('+') < 8 ? match : replacement(offset, match.length, source))
    .replace(/\(\s*\)|\[\s*\]/g, '')
    .replace(/\s+—(?=\s*[,;.!?]|\s*$)/g, '')
    .replace(/\s+([,;.!?])/g, '$1');
  const prose = embedded ? cleaned.replace(/(?<![\p{L}\p{N}_])(tại|từ|đến|tới|ở|đón|ghim),\s*(?=\p{L})/giu, '$1 ') : cleaned;
  return prose
    .replace(/,\s*,/g, ',')
    .replace(/,(?=\p{L})/gu, ', ')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/^[\s,;]+|[\s,;]+$/g, '');
}

export function displayAddressLabel(label: string): string {
  if (!label.trim()) return '';
  const separator = label.lastIndexOf(' — ');
  if (separator >= 0 && /^(?:ghim (?:phía (?:nam|bắc|tây|đông)|ở giữa|[a-z]|\d+)|kết quả [a-z])$/iu.test(label.slice(separator + 3))) {
    return (withoutMapTokens(label.slice(0, separator)) || pinLabel) + label.slice(separator);
  }
  return withoutMapTokens(label) || pinLabel;
}

export function displayAddress(value: unknown, fallback: string): string {
  const label = value && typeof value === 'object' && 'display_address' in value && typeof value.display_address === 'string'
    ? value.display_address : '';
  return displayAddressLabel(label) || fallback;
}

export function displayAddressMentions(text: string): string {
  return withoutMapTokens(text, true) || (text.trim() ? pinLabel : '');
}

/** Keep duplicate visible labels selectable by their original IDs and list order. */
export function addressChoiceLabels(choices: readonly { label: string }[]): string[] {
  const labels = choices.map(({ label }) => displayAddressLabel(label));
  const keys = labels.map(label => label.normalize('NFC').toLocaleLowerCase('vi'));
  return labels.map((label, index) => keys.indexOf(keys[index]) === keys.lastIndexOf(keys[index])
    ? label : `${label} — Ghim ${index + 1}`);
}
