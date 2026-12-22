import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { ReconciliationDialog } from '@/shared/ui/ReconciliationDialog';
import type { RouteQuoteIssue } from '../model/useBookingController';

const action = 'gsm:inline-flex gsm:min-h-11 gsm:items-center gsm:justify-center gsm:gap-2 gsm:rounded-xl gsm:px-4 gsm:py-2 gsm:text-[15px] gsm:font-bold gsm:focus-visible:outline-2 gsm:focus-visible:outline-offset-3 gsm:focus-visible:outline-[var(--focus)]';

export function RouteQuoteDialog({ issue, onEdit, onRetry, returnFocus }: {
  issue: RouteQuoteIssue; onEdit: () => void; onRetry: () => void; returnFocus: () => HTMLElement | null;
}) {
  return <ReconciliationDialog title={issue.title} description={issue.description} onDismiss={onEdit} returnFocus={returnFocus}
    presentation={{
      className: 'gsm-surface-dialog gsm-quote-dialog',
      headerClassName: 'gsm:flex gsm:items-start gsm:gap-4',
      copyClassName: 'gsm:min-w-0',
      actionsClassName: 'gsm:mt-5 gsm:flex gsm:flex-wrap gsm:justify-end gsm:gap-2',
      icon: <span className="gsm:grid gsm:size-11 gsm:shrink-0 gsm:place-items-center gsm:rounded-xl gsm:bg-[var(--green-soft)] gsm:text-[var(--green-dark)]">
        <DesktopIcon name={issue.icon} size={23} />
      </span>,
    }}>
    <button type="button" className={`${action} gsm:border gsm:border-solid gsm:border-[var(--border)] gsm:bg-[var(--surface)] gsm:text-[var(--ink)] gsm:hover:brightness-95`}
      onClick={onEdit}>Sửa hành trình</button>
    {issue.retryLabel && <button type="button"
      className={`${action} gsm:border-0 gsm:[background:var(--gsm-dialog-cta)] gsm:text-[#052026] gsm:hover:brightness-105`}
      onClick={onRetry}><DesktopIcon name="refresh" size={18} />{issue.retryLabel}</button>}
  </ReconciliationDialog>;
}
