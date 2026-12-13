export interface HealthResponse {
    status: string;
    service: string;
    version: string;
    environment: string;
}

export interface ApiErrorResponse {
    detail?: string;
    message?: string;
}