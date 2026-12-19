export type QuantityStatus =
  | 'explicitly_mentioned'
  | 'visually_observed'
  | 'ai_estimated'
  | 'not_specified'
  | 'needs_confirmation';

export type VerificationStatus =
  | 'explicit'
  | 'visually_observed'
  | 'needs_confirmation';

export type ConfidenceLevel = 'high' | 'medium' | 'low';
export type ObservationSource = 'audio' | 'visual' | 'both' | 'user';
export type AppMode = 'demo' | 'live';

export type GestureType =
  | 'pinching_gesture'
  | 'handful_gesture'
  | 'spoon_measurement'
  | 'pouring'
  | 'stirring'
  | 'ingredient_addition'
  | 'approximate_hand_measure'
  | 'uncertain_or_not_visible';

export type CookingStageCode =
  | 'raw_ingredients'
  | 'heating'
  | 'color_change'
  | 'texture_change'
  | 'liquid_reduction'
  | 'mixing'
  | 'final_preparation'
  | 'uncertain';

export type ActionVisibility =
  | 'clearly_visible'
  | 'partially_visible'
  | 'uncertain'
  | 'not_visible';

export interface Ingredient {
  name: string;
  quantity: string | null;
  unit: string | null;
  preparation_note?: string | null;
  confidence: ConfidenceLevel;
  source: ObservationSource;
  status: QuantityStatus;
}

export interface CookingStep {
  speech_start?: number | null;
  speech_end?: number | null;
  needs_measure?: boolean;
  step_number: number;
  instruction: string;
  spoken_instruction?: string | null;
  stage?: string | null;
  cooking_stage_code?: CookingStageCode | null;
  detected_action?: string | null;
  gesture_type?: GestureType | null;
  ai_interpretation?: string | null;
  visual_cue?: string | null;
  approximate_quantity?: string | null;
  timestamp?: string | null;
  timestamp_seconds?: number | null;
  frame_url?: string | null;
  visibility?: ActionVisibility;
  duration_note?: string | null;
  duration_status?: QuantityStatus;
  confidence: ConfidenceLevel;
  uncertainty_explanation?: string | null;
}

export interface VisualCue {
  timestamp?: string | null;
  timestamp_seconds?: number | null;
  stage: string;
  cooking_stage_code?: CookingStageCode;
  gesture_type?: GestureType;
  observation: string;
  ai_interpretation?: string | null;
  approximate_quantity_cue?: string | null;
  visibility?: ActionVisibility;
  frame_url?: string | null;
  confidence: ConfidenceLevel;
  uncertainty_explanation?: string | null;
  linked_step?: number | null;
}

export interface ConfidenceSummary {
  workflow?: {sdk:string; storage:string; sample:boolean; nodes:{name:string;status:string;ms:number;result:string}[]};
  overall_confidence: ConfidenceLevel;
  audio_clarity: string;
  visual_clarity: string;
  source_mode: AppMode;
  notes?: string | null;
}

export interface Recipe {
  id: string;
  title: string;
  cook_name: string | null;
  language: string;
  cuisine: string | null;
  category: string | null;
  description: string | null;
  prep_time: string | null;
  cook_time: string | null;
  servings: string | null;
  media_url: string | null;
  cover_image_url: string | null;
  transcript: string;
  translation: string | null;
  ingredients: Ingredient[];
  steps: CookingStep[];
  visual_cues: VisualCue[];
  family_tips: string[];
  uncertainties: string[];
  warnings: string[];
  confidence_summary: ConfidenceSummary;
  source_mode: AppMode;
  is_demo: boolean;
  is_approved: boolean;
  share_token: string | null;
  created_at: string;
  updated_at: string;
}

export interface RecipeUpdatePayload {
  title?: string;
  cook_name?: string | null;
  language?: string;
  cuisine?: string | null;
  category?: string | null;
  description?: string | null;
  prep_time?: string | null;
  cook_time?: string | null;
  servings?: string | null;
  ingredients?: Ingredient[];
  steps?: CookingStep[];
  visual_cues?: VisualCue[];
  family_tips?: string[];
  uncertainties?: string[];
  warnings?: string[];
  transcript?: string;
  translation?: string | null;
  is_approved?: boolean;
}

export interface HealthInfo {
  ec2_hosted?: boolean;
  local_models?: boolean;
  bedrock_vision?: boolean;
  status: string;
  app_name: string;
  mode: AppMode;
  aws_credentials_configured: boolean;
  aws_region: string;
  ai_provider: string;
  bedrock_model_id: string;
  ffmpeg_available: boolean;
  max_upload_size_mb: number;
  allowed_extensions: string[];
  supported_languages: Array<{
    display_name: string;
    transcribe_code: string;
    native_label: string;
  }>;
  timestamp: string;
}

export interface UploadResponse {
  job_id: string;
  filename: string;
  original_filename: string;
  media_kind: 'video' | 'audio' | 'image';
  file_size_bytes: number;
  recipe_title: string;
  cook_name: string | null;
  language: string;
  cuisine: string | null;
  description: string | null;
  mode: AppMode;
  status: string;
  current_stage: string;
  created_at: string;
}

export interface StageStatus {
  key: string;
  label: string;
  status: 'pending' | 'in_progress' | 'completed' | 'skipped' | 'failed';
  message: string | null;
  updated_at: string | null;
}

export interface ProcessingStatus {
  job_id: string;
  filename: string;
  original_filename: string;
  media_kind: 'video' | 'audio' | 'image';
  recipe_title: string;
  cook_name: string | null;
  language: string;
  mode: AppMode;
  status: 'uploaded' | 'processing' | 'completed' | 'failed';
  current_stage: string;
  progress_percent: number;
  status_message: string;
  stages: StageStatus[];
  error_message: string | null;
  recipe_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface TranscriptSegment {
  start_time: string | null;
  end_time: string | null;
  start_seconds?: number | null;
  end_seconds?: number | null;
  text: string;
  confidence: number | null;
}

export interface TranscriptionInfo {
  job_id: string;
  recipe_title: string;
  language: string;
  mode: AppMode;
  transcript: string;
  segments: TranscriptSegment[];
  transcription_job_name: string | null;
  warnings: string[];
}

export interface DashboardStats {
  mode: AppMode;
  aws_configured: boolean;
  total_recipes: number;
  user_preserved_recipes: number;
  demo_recipes: number;
  approved_recipes: number;
  active_jobs: number;
  language_breakdown: Array<{ name: string; value: number }>;
  cuisine_breakdown: Array<{ name: string; value: number }>;
  recent_recipes: Recipe[];
  recent_jobs: ProcessingStatus[];
}

export interface CookingEvent {
  id: string;
  recipe_id: string;
  event_index: number;
  timestamp: string | null;
  timestamp_seconds: number | null;
  transcript: string | null;
  translated_transcript: string | null;
  detected_action: string | null;
  gesture_type: string | null;
  ingredient: string | null;
  quantity_description: string | null;
  visual_evidence: string | null;
  frame_url: string | null;
  cooking_stage: string | null;
  visual_cue: string | null;
  ai_interpretation: string | null;
  confidence: ConfidenceLevel;
  source: ObservationSource;
  verification_status: VerificationStatus;
  visibility: ActionVisibility;
  uncertainty: string | null;
  user_edited: boolean;
}

export interface FrameMetadata {
  frame_name: string;
  frame_url: string;
  timestamp: string | null;
  timestamp_seconds: number | null;
  cooking_stage: string | null;
  gesture_type: string | null;
  brightness_score: number | null;
  blur_score: number | null;
  quality_warning: string | null;
  matched_segment_index?: number | null;
  matched_segment_text?: string | null;
  matched_segment_start_seconds?: number | null;
  matched_segment_end_seconds?: number | null;
  timestamp_delta_seconds?: number | null;
}

export interface RecipeTranscriptData {
  recipe_id: string;
  language: string;
  transcript: string;
  translation: string | null;
  segments: TranscriptSegment[];
  cultural_expressions: Array<{ expression: string; matched_text: string; meaning: string }>;
  warnings: string[];
}

export interface FamilyMemoryData {
  recipe_id: string;
  cook_name: string | null;
  story_title: string | null;
  family_story: string | null;
  regional_tradition: string | null;
  special_techniques: string[];
  secret_ingredients: string[];
  personal_tips: string[];
  audio_snippets: Array<{ timestamp?: string | null; quote?: string | null }>;
  video_moments: Array<{ timestamp?: string | null; timestamp_seconds?: number | null; label?: string | null; frame_url?: string | null }>;
  updated_at?: string | null;
}

export interface TimelineData {
  recipe_id: string;
  title: string;
  language: string;
  source_mode: AppMode;
  media_url: string | null;
  transcript: string;
  translation: string | null;
  cooking_events: CookingEvent[];
  frames: FrameMetadata[];
  warnings: string[];
}
