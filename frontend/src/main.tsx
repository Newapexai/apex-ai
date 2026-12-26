import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Component, StrictMode, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { ApiError } from './api/client';
import { App } from './App';
import { PHONE } from './lib/phone';
import { PhoneRouter } from './phone/router';
import './styles.css';

const client = new QueryClient({
  queryCache: new QueryCache({
    onError: (e) => {
      if (e instanceof ApiError && e.status === 401) window.dispatchEvent(new Event('apex:unpaired'));
    },
  }),
  defaultOptions: {
    queries: {
      // The server already retries providers. Only a lost connection is worth a second try here.
      retry: (n, e) => n < 1 && e instanceof ApiError && e.status === 0,
      refetchOnWindowFocus: true,
    },
  },
});

/** A fault in one screen shows a message instead of an empty page. */
class Guard extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <main className="mx-auto max-w-lg p-6">
        <h1 className="text-xl">This screen failed</h1>
        <p className="mt-1 text-sm text-soft">Your data is safe{PHONE ? '' : ' on the PC'}. Reload the page to go on.</p>
        <pre className="mt-3 overflow-x-auto rounded-md bg-panel p-3 text-xs">{this.state.error.message}</pre>
        <button type="button" className="mt-4 rounded-md bg-brass px-4 py-2 font-semibold text-on-brass" onClick={() => location.reload()}>
          Reload
        </button>
      </main>
    );
  }
}

const Router = PHONE ? PhoneRouter : BrowserRouter;
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <Router>
        <Guard>
          <App />
        </Guard>
      </Router>
    </QueryClientProvider>
  </StrictMode>,
);

if (!PHONE && 'serviceWorker' in navigator && import.meta.env.PROD) window.addEventListener('load', () => void navigator.serviceWorker.register('/sw.js').catch(() => undefined));
