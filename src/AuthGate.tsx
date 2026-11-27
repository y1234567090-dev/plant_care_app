import { useCallback, useEffect, useRef, useState } from 'react';
import App from './App';
import { ApiError, Garden, Session, fetchGarden, loadSession, saveGarden, storeSession } from './api';
import { LoginPage } from './components/LoginPage';

/** Shows the login page, then loads the user's garden and keeps it saved. */
export function AuthGate() {
  const [session, setSession] = useState<Session | null>(() => loadSession());

  const change = useCallback((next: Session | null) => {
    storeSession(next);
    setSession(next);
  }, []);

  if (!session) return <LoginPage onLogin={change} />;
  return <GardenLoader key={session.token} session={session} onSignOut={() => change(null)} />;
}

function GardenLoader({ session, onSignOut }: { session: Session; onSignOut: () => void }) {
  const [garden, setGarden] = useState<Garden | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const version = useRef(0);
  const latest = useRef<Garden | null>(null);
  const saved = useRef('');
  const busy = useRef(false);

  const fail = useCallback((err: unknown) => {
    if (err instanceof ApiError && err.status === 401) onSignOut();
    else setError(err instanceof Error ? err.message : 'Something went wrong.');
  }, [onSignOut]);

  useEffect(() => {
    fetchGarden(session.token)
      .then(({ version: v, ...data }) => {
        version.current = v;
        // Same key order as App sends, so loading alone never triggers a save.
        const { plants, nextId, wateringEvents } = data;
        latest.current = { plants, nextId, wateringEvents };
        saved.current = JSON.stringify(latest.current);
        setGarden(latest.current);
      })
      .catch(fail);
    // Load once per signed-in session
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session.token]);

  // Saves run one at a time, always sending the newest data.
  const flush = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    try {
      while (latest.current && JSON.stringify(latest.current) !== saved.current) {
        const sending = latest.current;
        version.current = (await saveGarden(session.token, sending, version.current)).version;
        saved.current = JSON.stringify(sending);
      }
      setError(null);
    } catch (err) {
      fail(err);
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }, [session.token, fail]);

  const handleChange = useCallback((next: Garden) => {
    latest.current = next;
    void flush();
  }, [flush]);

  const handleSignOut = async () => {
    await flush();
    const unsaved = latest.current && JSON.stringify(latest.current) !== saved.current;
    if (unsaved && !window.confirm('Some changes are not saved. Sign out anyway?')) return;
    onSignOut();
  };

  if (!garden) {
    return (
      <main className="flex min-h-screen flex-col items-center justify-center gap-3 px-4 text-center text-sm">
        <p role="status">{error ?? 'Loading your plants…'}</p>
        {error && (
          <button type="button" className="underline" onClick={() => window.location.reload()}>Try again</button>
        )}
        <button type="button" className="underline" onClick={onSignOut}>Sign out</button>
      </main>
    );
  }

  return (
    <>
      <div className="flex flex-wrap items-center justify-end gap-3 bg-[var(--bg-muted)] px-5 py-2 text-xs text-[var(--text-secondary)]">
        {error ? (
          <span role="alert" className="font-medium text-[var(--status-danger)]">
            Not saved: {error}{' '}
            <button type="button" className="underline" onClick={() => void flush()}>Retry</button>
          </span>
        ) : (
          <span role="status">{saving ? 'Saving…' : 'All changes saved'}</span>
        )}
        <span>{session.user.name}</span>
        <button type="button" className="font-medium underline" onClick={() => void handleSignOut()}>Sign out</button>
      </div>
      <App userId={session.user.id} initialGarden={garden} onGardenChange={handleChange} />
    </>
  );
}
