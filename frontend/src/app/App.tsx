import { MotionConfig } from 'framer-motion';
import { RouterProvider } from 'react-router-dom';
import { AppProviders } from './providers/AppProviders';
import { router } from './router';

export function App() {
  return <MotionConfig reducedMotion="user"><AppProviders><RouterProvider router={router} /></AppProviders></MotionConfig>;
}
