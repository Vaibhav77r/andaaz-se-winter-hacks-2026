import axios from 'axios';
import type {
  CookingEvent,
  DashboardStats,
  FamilyMemoryData,
  FrameMetadata,
  HealthInfo,
  ProcessingStatus,
  Recipe,
  RecipeTranscriptData,
  RecipeUpdatePayload,
  TimelineData,
  TranscriptionInfo,
  UploadResponse,
} from '../types/recipe';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

export function getApiErrorMessage(err: unknown, fallback = 'An unexpected error occurred.'): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (err.message) {
      return err.message;
    }
  } else if (err instanceof Error) {
    return err.message;
  }
  return fallback;
}

export async function fetchHealth(): Promise<HealthInfo> {
  const { data } = await api.get<HealthInfo>('/api/health');
  return data;
}

export async function fetchDashboardStats(): Promise<DashboardStats> {
  const { data } = await api.get<DashboardStats>('/api/dashboard/stats');
  return data;
}

export async function uploadCookingMedia(
  formData: FormData,
  onProgress?: (percent: number) => void
): Promise<UploadResponse> {
  const { data } = await api.post<UploadResponse>('/api/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 300000,
    onUploadProgress: (event) => {
      if (event.total && onProgress) {
        onProgress(Math.round((event.loaded * 100) / event.total));
      }
    },
  });
  return data;
}

export async function fetchSampleDemoAudioFile(): Promise<File> {
  const response = await api.get<Blob>('/api/demo/sample-audio', { responseType: 'blob' });
  return new File([response.data], 'grandmas_gajar_halwa_demo.wav', { type: 'audio/wav' });
}

export async function fetchSampleDemoVideoFile(): Promise<File> {
  const response = await api.get<Blob>('/api/demo/sample-video', { responseType: 'blob' });
  return new File([response.data], 'grandmas_gajar_halwa_video_demo.mp4', { type: 'video/mp4' });
}

export async function startProcessingJob(jobId: string): Promise<{ job_id: string; status: string }> {
  const { data } = await api.post(`/api/process/${jobId}`);
  return data;
}

export async function fetchProcessingStatus(jobId: string): Promise<ProcessingStatus> {
  const { data } = await api.get<ProcessingStatus>(`/api/process/${jobId}/status`);
  return data;
}

export async function fetchJobTranscription(jobId: string): Promise<TranscriptionInfo> {
  const { data } = await api.get<TranscriptionInfo>(`/api/transcription/${jobId}`);
  return data;
}

export async function fetchRecipes(params?: {
  q?: string;
  language?: string;
  cuisine?: string;
  category?: string;
  only_user_saved?: boolean;
}): Promise<Recipe[]> {
  const { data } = await api.get<Recipe[]>('/api/recipes', { params });
  return data;
}

export async function fetchRecipe(recipeId: string): Promise<Recipe> {
  const { data } = await api.get<Recipe>(`/api/recipes/${recipeId}`);
  return data;
}

export async function fetchSharedRecipe(shareToken: string): Promise<Recipe> {
  const { data } = await api.get<Recipe>(`/api/recipes/shared/${shareToken}`);
  return data;
}

export async function updateRecipe(recipeId: string, payload: RecipeUpdatePayload): Promise<Recipe> {
  const { data } = await api.put<Recipe>(`/api/recipes/${recipeId}`, payload);
  return data;
}

export async function deleteRecipe(recipeId: string): Promise<void> {
  await api.delete(`/api/recipes/${recipeId}`);
}

export async function translateRecipe(recipeId: string, targetLanguage = 'English'): Promise<Recipe> {
  const { data } = await api.post<Recipe>(`/api/recipes/${recipeId}/translate`, {
    target_language: targetLanguage,
  });
  return data;
}

export async function shareRecipe(
  recipeId: string
): Promise<{ recipe_id: string; share_token: string; share_path: string }> {
  const { data } = await api.post(`/api/recipes/${recipeId}/share`);
  return data;
}

export async function downloadRecipePdf(recipeId: string, title: string): Promise<void> {
  const response = await api.post<Blob>(`/api/recipes/${recipeId}/generate-pdf`, null, {
    responseType: 'blob',
  });
  const blobUrl = URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
  const link = document.createElement('a');
  const safeName = title.replace(/[^a-zA-Z0-9_-]+/g, '_').replace(/^_+|_+$/g, '') || 'andaaz_se_recipe';
  link.href = blobUrl;
  link.setAttribute('download', `${safeName}.pdf`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
}

export async function fetchRecipeTimeline(recipeId: string): Promise<TimelineData> {
  const { data } = await api.get<TimelineData>(`/api/recipes/${recipeId}/timeline`);
  return data;
}

export async function fetchRecipeCookingEvents(recipeId: string): Promise<CookingEvent[]> {
  const { data } = await api.get<CookingEvent[]>(`/api/recipes/${recipeId}/cooking-events`);
  return data;
}

export async function updateRecipeCookingEvent(
  recipeId: string,
  eventId: string,
  payload: Partial<CookingEvent>
): Promise<CookingEvent> {
  const { data } = await api.put<CookingEvent>(
    `/api/recipes/${recipeId}/cooking-events/${eventId}`,
    payload
  );
  return data;
}

export async function fetchRecipeFrames(recipeId: string): Promise<FrameMetadata[]> {
  const { data } = await api.get<FrameMetadata[]>(`/api/recipes/${recipeId}/frames`);
  return data;
}

export async function fetchRecipeTranscript(recipeId: string): Promise<RecipeTranscriptData> {
  const { data } = await api.get<RecipeTranscriptData>(`/api/recipes/${recipeId}/transcript`);
  return data;
}

export async function verifyRecipeStatus(
  recipeId: string,
  payload: { approved?: boolean; mark_all_events_verified?: boolean; verification_note?: string }
): Promise<{ recipe_id: string; is_approved: boolean; total_events: number; verified_events: number }> {
  const { data } = await api.post(`/api/recipes/${recipeId}/verify`, payload);
  return data;
}

export async function fetchFamilyMemory(recipeId: string): Promise<FamilyMemoryData> {
  const { data } = await api.get<FamilyMemoryData>(`/api/recipes/${recipeId}/family-memory`);
  return data;
}

export async function saveFamilyMemory(
  recipeId: string,
  payload: Partial<FamilyMemoryData>
): Promise<FamilyMemoryData> {
  const { data } = await api.put<FamilyMemoryData>(`/api/recipes/${recipeId}/family-memory`, payload);
  return data;
}
