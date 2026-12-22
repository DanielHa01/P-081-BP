import './address-choice-utilities.css';

export function AddressChoiceLabel({ label, alternatives }: { label: string; alternatives: string[] }) {
  const words = label.split(/\s+/);
  const matches = alternatives.filter(other => other !== label).map(other => {
    const compared = other.split(/\s+/);
    let prefix = 0;
    let suffix = 0;
    const length = Math.min(words.length, compared.length);
    while (prefix < length && words[prefix] === compared[prefix]) prefix++;
    while (suffix < length - prefix && words.at(-1 - suffix) === compared.at(-1 - suffix)) suffix++;
    return { prefix, suffix };
  }).sort((a, b) => b.prefix + b.suffix - a.prefix - a.suffix);
  const match = matches[0];
  if (!match || match.prefix + match.suffix < 2 || match.prefix + match.suffix >= words.length) return label;
  const start = words.slice(0, match.prefix).join(' ');
  const emphasis = words.slice(match.prefix, words.length - match.suffix).join(' ');
  const end = words.slice(words.length - match.suffix).join(' ');
  return <>{start && start + ' '}<b className="gsm:font-extrabold gsm:text-[var(--call-accent)]">{emphasis}</b>{end && ' ' + end}</>;
}
