import { PlantRecord, WateringEventRecord } from './types/plant';

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:5000').replace(/\/$/, '');
const SESSION_KEY = 'plant_care_session_v2';

export interface User {
  id: number;
  name: string;
  email: string;
}

export interface Session {
  token: string;
  user: User;
}

export interface Garden {
  plants: PlantRecord[];
  nextId: number;
  wateringEvents: WateringEventRecord[];
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, method: string, body?: unknown, token?: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError('Cannot reach the server. It may be waking up, so try again in a minute.', 0);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(data.error ?? 'Something went wrong on the server.', response.status);
  }
  return data as T;
}

export const register = (name: string, email: string, password: string) =>
  request<Session>('/api/register', 'POST', { name, email, password });

export const login = (email: string, password: string) =>
  request<Session>('/api/login', 'POST', { email, password });

export const fetchGarden = (token: string) =>
  request<Garden & { version: number }>('/api/garden', 'GET', undefined, token);

export const saveGarden = (token: string, garden: Garden, version: number) =>
  request<{ version: number }>('/api/garden', 'PUT', { ...garden, version }, token);

export function loadSession(): Session | null {
  try {
    const parsed = JSON.parse(localStorage.getItem(SESSION_KEY) ?? 'null');
    return parsed?.token && parsed?.user ? parsed : null;
  } catch {
    return null;
  }
}

export function storeSession(session: Session | null): void {
  try {
    if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else localStorage.removeItem(SESSION_KEY);
  } catch {
    // The session just won't survive a reload
  }
}
