/** Valores inyectados al compilar (ver lynx.config.ts). Vacíos = la app usa datos simulados. */
export const apiConfig = {
  baseUrl: __API_URL__,
  token: __API_TOKEN__,
};

export const isApiConfigured = apiConfig.baseUrl !== '' && apiConfig.token !== '';
