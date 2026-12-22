import { createContext, useContext } from 'react';

export const FeedbackContext = createContext<(message: string) => void>(() => {});

export function useFeedback() {
  return useContext(FeedbackContext);
}
