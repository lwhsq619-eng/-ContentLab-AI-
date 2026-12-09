import { apiErrorMessage } from "@/lib/i18n";

export interface User {
  id: number;
  email: string;
  role: string;
  created_at: string;
}

export interface ApiErrorResponse {
  error?: {
    code?: string;
    message?: string;
  };
}

export function getApiErrorMessage(payload: ApiErrorResponse, fallback: string): string {
  return apiErrorMessage(payload, fallback);
}

