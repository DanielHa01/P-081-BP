import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import '@/shared/styles/global.css';
import '@/shared/styles/figma-desktop.css';
import '@/shared/styles/desktop-frames.css';
import '@/shared/motion/movie-motion.css';
import '@/shared/styles/workspace-palette.css';

const root = document.getElementById('root');
if (!root) throw new Error('Missing #root element.');
createRoot(root).render(<StrictMode><App /></StrictMode>);
