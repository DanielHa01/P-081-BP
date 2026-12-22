import { useCallback, useState, type ReactNode } from 'react';
import { FeedbackProvider } from '@/shared/ui/feedback/FeedbackProvider';
import { AuthProvider, realAuthGateway, useAuth } from '@/modules/auth';
import { createDemoRideStore, transitionDemoCall, RideProvider, type DemoRideStore } from '@/modules/booking';
import { canDemoOperatorAccess, confirmDemoOperatorHandoff, createDemoSupportStore, getDemoSupportOperation, SupportProvider, type DemoSupportStore } from '@/modules/handoff';
import { env } from '@/shared/config';
import { SessionQueryScope } from './SessionQueryScope';
import { PendingProvider, type BookingRecovery } from '@/shared/lib/PendingProvider';
import { ThemeProvider } from '@/shared/theme/ThemeProvider';

export function AppProviders({ children }: { children: ReactNode }) {
  const [demoStore] = useState(() => import.meta.env.DEV && env.demo
    ? createDemoRideStore(import.meta.env.VITE_QA_SCENARIO === 'booking_processing' ? 'booking_processing' : 'happy')
    : undefined);
  const [supportStore] = useState(() => import.meta.env.DEV && env.demo ? createDemoSupportStore() : undefined);
  return (
    <ThemeProvider><FeedbackProvider><AuthProvider demo={env.demo} gateway={realAuthGateway}>
      <SessionPendingProvider><SessionQueryScope><SessionRideProvider store={demoStore} supportStore={supportStore}>{children}</SessionRideProvider></SessionQueryScope></SessionPendingProvider>
    </AuthProvider></FeedbackProvider></ThemeProvider>
  );
}

function SessionPendingProvider({ children }: { children: ReactNode }) {
  const { session, status, demo } = useAuth();
  const [recoveries, setRecoveries] = useState<Record<string, BookingRecovery>>({});
  const rememberBooking = useCallback((recovery: BookingRecovery) =>
    setRecoveries((current) => ({ ...current, [recovery.actorId]: recovery })), []);
  const forgetBooking = useCallback((actorId: string) => setRecoveries((current) => {
    const next = { ...current };
    delete next[actorId];
    return next;
  }), []);
  const recovery = session ? recoveries[session.user.id] : undefined;
  // Keep uncertain booking references across sign-in while resetting all other workspace state by account.
  return <PendingProvider key={session?.user.id ?? 'anonymous'} actorId={demo ? undefined : session?.user.id}
    bookingRecovery={recovery} rememberBooking={rememberBooking} forgetBooking={forgetBooking}
    clearStoredSupport={status === 'anonymous'}>{children}</PendingProvider>;
}

function SessionRideProvider({ children, store, supportStore }: { children: ReactNode; store?: DemoRideStore; supportStore?: DemoSupportStore }) {
  const { session, demo } = useAuth();
  const identity = session ? `${session.source}:${session.user.id}` : 'anonymous';
  const role = session?.roles.includes('operator') ? 'operator' : 'customer';
  if (import.meta.env.DEV && demo && store && supportStore) return <RideProvider key={identity} demo={demo} role={role} store={store}
    lookupOtherOperation={(key, operation) => getDemoSupportOperation(supportStore, role, key, operation)}
    canReadOperatorCall={(id) => canDemoOperatorAccess(supportStore, id)}
    confirmDemoHandoff={(id, confirm) => confirmDemoOperatorHandoff(supportStore, id, confirm)}><SupportProvider demo={demo} role={role} store={supportStore}
    transitionCall={(id, from, to, revision) => transitionDemoCall(store, id, from, to, revision)}>{children}</SupportProvider></RideProvider>;
  return <RideProvider key={identity} demo={false} role={role}><SupportProvider demo={false} role={role}>{children}</SupportProvider></RideProvider>;
}
