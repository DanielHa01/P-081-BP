import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { createDemoRideGateway, type ConfirmDemoHandoff, type DemoRideStore } from './demo-ride.gateway';
import { realRideGateway, type RideGateway, type RideObject } from './ride.gateway';
import type { MapRoute } from '../model/service-option';
import type { RideDeadlineMemory } from '../model/ride-deadline';

type BookedRouteMemory = { read: (key: string) => MapRoute | undefined; remember: (key: string, route: MapRoute) => void };
type RideContextValue = { gateway: RideGateway; activeCallId: string | null; setActiveCallId: (id: string | null) => void; bookedRouteMemory: BookedRouteMemory; deadlineMemory: RideDeadlineMemory };
const RideContext = createContext<RideContextValue | null>(null);

export function RideProvider({ demo, role, store, lookupOtherOperation, canReadOperatorCall, confirmDemoHandoff, children }: { demo: boolean; role: 'customer' | 'operator'; store?: DemoRideStore; lookupOtherOperation?: (key: string, operation: string) => RideObject | null; canReadOperatorCall?: (callId: string) => boolean; confirmDemoHandoff?: ConfirmDemoHandoff; children: ReactNode }) {
  const [gateway] = useState(() => import.meta.env.DEV && demo ? createDemoRideGateway(role, store, lookupOtherOperation, canReadOperatorCall, confirmDemoHandoff) : realRideGateway);
  const [activeCallId, setActiveCallId] = useState<string | null>(null);
  const [deadlineMemory] = useState<RideDeadlineMemory>(() => new Map());
  const entry = useRef<{ key: string; route: MapRoute; timeout: number } | null>(null);
  useEffect(() => () => {
    window.clearTimeout(entry.current?.timeout);
    entry.current = null;
  }, []);
  const bookedRouteMemory = useMemo<BookedRouteMemory>(() => ({
    read(key) {
      const current = entry.current;
      return current?.key === key && Date.parse(current.route.expires_at) > Date.now() ? current.route : undefined;
    },
    remember(key, route) {
      const remaining = Date.parse(route.expires_at) - Date.now();
      if (!(remaining > 0) || (entry.current?.key === key && entry.current.route === route)) return;
      window.clearTimeout(entry.current?.timeout);
      entry.current = { key, route, timeout: window.setTimeout(() => { entry.current = null; }, remaining) };
    },
  }), []);
  const value = useMemo(() => ({ gateway, activeCallId, setActiveCallId, bookedRouteMemory, deadlineMemory }), [gateway, activeCallId, bookedRouteMemory, deadlineMemory]);
  return <RideContext.Provider value={value}>{children}</RideContext.Provider>;
}

export function useBookedRouteMemory() {
  return useContext(RideContext)?.bookedRouteMemory;
}

export function useRideGateway(): RideGateway {
  const context = useContext(RideContext);
  if (!context) throw new Error('RideProvider is missing');
  return context.gateway;
}

export function useRideSession(): Pick<RideContextValue, 'activeCallId' | 'setActiveCallId'> {
  const context = useContext(RideContext);
  if (!context) throw new Error('RideProvider is missing');
  return context;
}

export function useRideDeadlineMemory() {
  return useContext(RideContext)?.deadlineMemory;
}
