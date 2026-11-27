import React, { useState } from 'react';
import { Leaf } from 'lucide-react';
import { Session, login, register } from '../api';

const INPUT =
  'mt-1.5 block w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]/20';

export function LoginPage({ onLogin }: { onLogin: (session: Session) => void }) {
  const [isNew, setIsNew] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      onLogin(isNew ? await register(name, email, password) : await login(email, password));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-4 py-10 text-[var(--text-primary)]">
      <div className="w-full max-w-sm rounded-3xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-7">
        <Leaf className="h-8 w-8 text-[var(--status-healthy)]" />
        <h1 className="mt-3 font-display text-2xl font-semibold">Plant Care Tracker</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          {isNew ? 'Create your account.' : 'Sign in to see your plants.'}
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          {isNew && (
            <label className="block text-sm font-medium">
              Your name
              <input className={INPUT} name="name" required maxLength={80} autoComplete="name"
                value={name} onChange={(e) => setName(e.target.value)} />
            </label>
          )}
          <label className="block text-sm font-medium">
            Email
            <input className={INPUT} name="email" type="email" required autoComplete="email"
              value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="block text-sm font-medium">
            Password
            <input className={INPUT} name="password" type="password" required minLength={isNew ? 8 : undefined}
              autoComplete={isNew ? 'new-password' : 'current-password'}
              value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {error && (
            <p role="alert" className="text-sm text-[var(--status-danger)]">{error}</p>
          )}
          <button type="submit" disabled={busy}
            className="w-full rounded-full bg-[var(--accent-primary)] px-5 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] disabled:opacity-60">
            {busy ? 'Please wait…' : isNew ? 'Create account' : 'Sign in'}
          </button>
        </form>

        <button type="button" onClick={() => { setIsNew(!isNew); setError(null); }}
          className="mt-4 w-full text-sm font-medium text-[var(--status-healthy)] hover:underline">
          {isNew ? 'I already have an account' : 'Create a new account'}
        </button>
      </div>
    </main>
  );
}
