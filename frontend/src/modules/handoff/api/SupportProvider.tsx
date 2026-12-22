import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';
import { createDemoSupportGateway, type DemoSupportStore } from './demo-support.gateway';
import { realSupportGateway, type SupportGateway, type SupportObject } from './support.gateway';

type VoiceAnswer = { id: string; accepted: boolean } | null;
type SupportContextValue = { gateway: SupportGateway; activeHandoff: SupportObject | null; setActiveHandoff: (value: SupportObject | null) => void;
  voiceAnswer: VoiceAnswer; setVoiceAnswer: (value: VoiceAnswer) => void };
const SupportContext = createContext<SupportContextValue | null>(null);

type CallStatus = 'ACTIVE' | 'WAITING_HUMAN' | 'HUMAN_ACTIVE' | 'ENDED';
export function SupportProvider({ demo, role, transitionCall, store, children }: { demo: boolean; role: 'customer' | 'operator'; transitionCall?: (id: string, from: CallStatus, to: CallStatus, revision?: number) => void; store?: DemoSupportStore; children: ReactNode }) {
  const [gateway] = useState(() => import.meta.env.DEV && demo ? createDemoSupportGateway(role, transitionCall, store) : realSupportGateway);
  const [activeHandoff, setActiveHandoff] = useState<SupportObject | null>(null);
  const [voiceAnswer, setVoiceAnswer] = useState<VoiceAnswer>(null);
  const value = useMemo(() => ({ gateway, activeHandoff, setActiveHandoff, voiceAnswer, setVoiceAnswer }), [gateway, activeHandoff, voiceAnswer]);
  return <SupportContext.Provider value={value}>{children}</SupportContext.Provider>;
}

export function useSupportGateway(): SupportGateway {
  const context = useContext(SupportContext);
  if (!context) throw new Error('SupportProvider is missing');
  return context.gateway;
}

export function useSupportSession(): Omit<SupportContextValue, 'gateway'> {
  const context = useContext(SupportContext);
  if (!context) throw new Error('SupportProvider is missing');
  return context;
}
