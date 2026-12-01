import { apiConfig } from './config.js';

const TIMEOUT_MS = 8_000;

export class ApiRequestError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

interface RequestOptions {
  method?: 'GET' | 'PUT';
  body?: unknown;
  headers?: Record<string, string>;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await withTimeout(
    lynx.fetch(`${apiConfig.baseUrl}/api/v1${path}`, {
      method: options.method ?? 'GET',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        Authorization: `Bearer ${apiConfig.token}`,
        ...options.headers,
      },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    }),
  );
  const payload = await response.json();
  if (!response.ok) {
    throw new ApiRequestError(response.status, payload.error?.code ?? 'ERROR', payload.error?.message ?? 'Error');
  }
  return payload as T;
}

function withTimeout<T>(request: Promise<T>): Promise<T> {
  const timeout = new Promise<never>((_, reject) => {
    setTimeout(() => reject(new ApiRequestError(0, 'TIMEOUT', 'Sin respuesta del servidor')), TIMEOUT_MS);
  });
  return Promise.race([request, timeout]);
}
