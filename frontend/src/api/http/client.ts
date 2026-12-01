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

const PAGE_SIZE = 100;

interface PageDto<T> {
  data: T[];
  pagination: { next_cursor: string | null };
}

/** Recorre todas las páginas de una lista. `path` puede traer ya sus filtros. */
export async function fetchAllPages<T>(path: string): Promise<T[]> {
  const items: T[] = [];
  const separator = path.includes('?') ? '&' : '?';
  let cursor: string | null = null;
  do {
    const next: string = cursor ? `&cursor=${encodeURIComponent(cursor)}` : '';
    const page: PageDto<T> = await apiRequest(`${path}${separator}limit=${PAGE_SIZE}${next}`);
    items.push(...page.data);
    cursor = page.pagination.next_cursor;
  } while (cursor);
  return items;
}

function withTimeout<T>(request: Promise<T>): Promise<T> {
  const timeout = new Promise<never>((_, reject) => {
    setTimeout(() => reject(new ApiRequestError(0, 'TIMEOUT', 'Sin respuesta del servidor')), TIMEOUT_MS);
  });
  return Promise.race([request, timeout]);
}
