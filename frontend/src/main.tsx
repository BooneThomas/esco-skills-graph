import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';

// StrictMode runs effects twice in development to surface missing cleanups
// (e.g. a Cytoscape instance that is never destroyed). No effect in production.
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
