import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AppRoutes } from '../App';
import { AppProvider } from '../context/AppContext';
import { ToastProvider } from '../context/ToastContext';
import * as apiClient from '../api/client';
import type { DashboardStats, HealthInfo, ProcessingStatus, Recipe, TranscriptionInfo } from '../types/recipe';

const MOCK_HEALTH: HealthInfo = {
  status: 'healthy',
  app_name: 'Andaaz Se API',
  mode: 'demo',
  aws_credentials_configured: false,
  aws_region: 'us-east-1',
  ai_provider: 'bedrock',
  bedrock_model_id: 'demo-mock-provider',
  ffmpeg_available: true,
  max_upload_size_mb: 200,
  allowed_extensions: ['mp4', 'mov', 'mp3', 'wav', 'm4a', 'jpg', 'jpeg', 'png'],
  supported_languages: [
    { display_name: 'Hindi', transcribe_code: 'hi-IN', native_label: 'हिन्दी' },
    { display_name: 'Marathi', transcribe_code: 'mr-IN', native_label: 'मराठी' },
    { display_name: 'English', transcribe_code: 'en-IN', native_label: 'English' },
  ],
  timestamp: new Date().toISOString(),
};

const MOCK_RECIPE: Recipe = {
  id: 'demo-gajar-ka-halwa',
  title: "Grandmother's Gajar Ka Halwa",
  cook_name: 'Dadi (Kamla Devi)',
  language: 'Hindi',
  cuisine: 'North Indian',
  category: 'Traditional Dessert',
  description: 'Slow-simmered family heirloom carrot halwa.',
  prep_time: 'Needs confirmation',
  cook_time: 'Needs confirmation',
  servings: 'Not specified',
  media_url: null,
  cover_image_url: '/images/gajar-halwa.jpg',
  transcript: 'Gajar ko kaddukas karein aur aadha litre doodh daalein.',
  translation: 'Grate fresh carrots and pour half a litre of milk.',
  ingredients: [
    {
      name: 'Fresh Red Carrots',
      quantity: null,
      unit: null,
      preparation_note: 'Hand-grated bowlful',
      confidence: 'high',
      source: 'both',
      status: 'not_specified',
    },
    {
      name: 'Full-Cream Milk',
      quantity: '1/2',
      unit: 'litre',
      preparation_note: null,
      confidence: 'high',
      source: 'audio',
      status: 'explicitly_mentioned',
    },
  ],
  steps: [
    {
      step_number: 1,
      instruction: 'Grate fresh carrots and roast gently in ghee.',
      spoken_instruction: 'Taaze laal gajar kaddukas karein.',
      stage: 'Sautéing',
      cooking_stage_code: 'raw_ingredients',
      detected_action: 'Observed: finely grated red carrots gathered in ceramic bowl.',
      gesture_type: 'handful_gesture',
      ai_interpretation: 'Matches spoken bowlful of carrots.',
      visual_cue: 'Carrots soften slightly',
      approximate_quantity: '1 large bowlful',
      timestamp: '00:00',
      timestamp_seconds: 0.0,
      frame_url: '/images/hero-kitchen.jpg',
      visibility: 'clearly_visible',
      duration_note: null,
      duration_status: 'not_specified',
      confidence: 'high',
      uncertainty_explanation: null,
    },
    {
      step_number: 2,
      instruction: 'Add a small amount of ghee.',
      spoken_instruction: 'Ab thoda sa ghee daalo.',
      stage: 'Ghee Heating',
      cooking_stage_code: 'heating',
      detected_action: 'Observed: cook pours ghee from a small spoon into the pan.',
      gesture_type: 'spoon_measurement',
      ai_interpretation: 'Matches spoken small amount of ghee.',
      visual_cue: 'Ghee shimmers gently',
      approximate_quantity: 'Small spoon pour',
      timestamp: '00:12',
      timestamp_seconds: 12.0,
      frame_url: '/images/gajar-halwa.jpg',
      visibility: 'clearly_visible',
      duration_note: null,
      duration_status: 'not_specified',
      confidence: 'high',
      uncertainty_explanation: null,
    },
  ],
  visual_cues: [],
  family_tips: ['Add sugar only after milk thickens.'],
  uncertainties: ['Carrot quantity was not measured in grams.'],
  warnings: ['DEMONSTRATION SAMPLE'],
  confidence_summary: {
    overall_confidence: 'high',
    audio_clarity: 'Clear demo audio',
    visual_clarity: 'Sampled frames',
    source_mode: 'demo',
  },
  source_mode: 'demo',
  is_demo: true,
  is_approved: true,
  share_token: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const MOCK_STATS: DashboardStats = {
  mode: 'demo',
  aws_configured: false,
  total_recipes: 1,
  user_preserved_recipes: 0,
  demo_recipes: 1,
  approved_recipes: 1,
  active_jobs: 0,
  language_breakdown: [{ name: 'Hindi', value: 1 }],
  cuisine_breakdown: [{ name: 'North Indian', value: 1 }],
  recent_recipes: [MOCK_RECIPE],
  recent_jobs: [],
};

function renderAt(initialPath: string) {
  return render(
    <AppProvider>
      <ToastProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <AppRoutes />
        </MemoryRouter>
      </ToastProvider>
    </AppProvider>
  );
}

describe('Andaaz Se Frontend Workflows', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiClient, 'fetchHealth').mockResolvedValue(MOCK_HEALTH);
    vi.spyOn(apiClient, 'fetchRecipes').mockResolvedValue([MOCK_RECIPE]);
    vi.spyOn(apiClient, 'fetchRecipe').mockResolvedValue(MOCK_RECIPE);
    vi.spyOn(apiClient, 'fetchDashboardStats').mockResolvedValue(MOCK_STATS);
    vi.spyOn(apiClient, 'fetchRecipeTimeline').mockResolvedValue({
      recipe_id: 'demo-gajar-ka-halwa',
      title: MOCK_RECIPE.title,
      language: 'Hindi',
      source_mode: 'demo',
      media_url: null,
      transcript: MOCK_RECIPE.transcript,
      translation: MOCK_RECIPE.translation,
      cooking_events: [
        {
          id: 'ev-1',
          recipe_id: 'demo-gajar-ka-halwa',
          event_index: 1,
          timestamp: '00:00',
          timestamp_seconds: 0,
          transcript: 'Taaze laal gajar kaddukas karein.',
          translated_transcript: 'Grate fresh carrots.',
          detected_action: 'Grated carrots gathered in bowl',
          gesture_type: 'handful_gesture',
          ingredient: 'Carrots (Gajar)',
          quantity_description: '1 large bowlful',
          visual_evidence: 'Observed: grated carrots in bowl.',
          frame_url: '/images/hero-kitchen.jpg',
          cooking_stage: 'Raw Ingredients',
          visual_cue: 'Bright red grated carrots',
          ai_interpretation: 'Grate fresh carrots.',
          confidence: 'high',
          source: 'both',
          verification_status: 'visually_observed',
          visibility: 'clearly_visible',
          uncertainty: null,
          user_edited: false,
        },
        {
          id: 'ev-2',
          recipe_id: 'demo-gajar-ka-halwa',
          event_index: 2,
          timestamp: '00:12',
          timestamp_seconds: 12,
          transcript: 'Ab thoda sa ghee daalo.',
          translated_transcript: 'Now add a little ghee.',
          detected_action: 'Adding ghee',
          gesture_type: 'spoon_measurement',
          ingredient: 'Ghee',
          quantity_description: 'Small amount',
          visual_evidence: 'Spoon pouring ghee into pan.',
          frame_url: '/images/gajar-halwa.jpg',
          cooking_stage: 'Ghee Heating',
          visual_cue: 'Ghee shimmers gently',
          ai_interpretation: 'Add a small amount of ghee.',
          confidence: 'medium',
          source: 'both',
          verification_status: 'needs_confirmation',
          visibility: 'clearly_visible',
          uncertainty: 'Exact quantity cannot be established',
          user_edited: false,
        },
      ],
      frames: [
        {
          frame_name: 'frame_001.jpg',
          frame_url: '/images/hero-kitchen.jpg',
          timestamp: '00:00',
          timestamp_seconds: 0,
          cooking_stage: 'Raw Ingredients',
          gesture_type: 'handful_gesture',
          brightness_score: 145.0,
          blur_score: 120.0,
          quality_warning: null,
        },
      ],
      warnings: [],
    });
    vi.spyOn(apiClient, 'fetchFamilyMemory').mockResolvedValue({
      recipe_id: 'demo-gajar-ka-halwa',
      cook_name: 'Dadi (Kamla Devi)',
      story_title: "Grandmother's Special Touch",
      family_story: 'She always waits until the carrots release their natural aroma.',
      regional_tradition: 'North Indian winter tradition',
      special_techniques: ['Hand-grating carrots'],
      secret_ingredients: ['Crushed green cardamom'],
      personal_tips: ['Add sugar only after milk thickens.'],
      audio_snippets: [],
      video_moments: [],
    });
    vi.spyOn(apiClient, 'fetchRecipeTranscript').mockResolvedValue({
      recipe_id: 'demo-gajar-ka-halwa',
      language: 'Hindi',
      transcript: MOCK_RECIPE.transcript,
      translation: MOCK_RECIPE.translation,
      segments: [{ start_time: '0.0s', end_time: '5.0s', start_seconds: 0, end_seconds: 5, text: 'Ab thoda sa ghee daalo.', confidence: 0.95 }],
      cultural_expressions: [{ expression: 'Thoda sa', matched_text: 'thoda sa', meaning: 'A small visual amount.' }],
      warnings: [],
    });
  });

  it("discloses remote storage when hosted on EC2", async () => {
    vi.mocked(apiClient.fetchHealth).mockResolvedValue({...MOCK_HEALTH,ec2_hosted:true,local_models:true});
    renderAt("/studio");
    expect(await screen.findByText(/your private EC2 server/)).toBeInTheDocument();
    expect(screen.getByText("EC2 · Strands")).toBeInTheDocument();
    expect(screen.queryByText(/stay on this computer/)).toBeNull();
  });

  it("offers video recording and labels the illustrated demo separately", async () => {
    renderAt("/studio");
    await waitFor(() => expect(screen.getByRole("button",{name:"Try sample"})).toBeEnabled());
    expect(screen.getByRole("button",{name:"Record video"})).toBeInTheDocument();
    expect(screen.getByText(/Synthetic narration/)).toBeInTheDocument();
    expect(screen.getByText(/stay on this computer/)).toBeInTheDocument();
  });

  it("shows the actual workflow result, allows replay selection and saves a user amount", async () => {
    const user=userEvent.setup();
    vi.spyOn(HTMLMediaElement.prototype,"pause").mockImplementation(()=>{});
    const save=vi.spyOn(apiClient,"updateRecipe").mockResolvedValue(MOCK_RECIPE);
    vi.mocked(apiClient.fetchRecipe).mockResolvedValue({...MOCK_RECIPE,confidence_summary:{
      ...MOCK_RECIPE.confidence_summary,workflow:{sdk:"1",storage:"Local disk",sample:true,
      nodes:[{name:"Alignment",status:"completed",ms:101,result:"2 linked frames"}]}}});
    vi.spyOn(apiClient,"fetchProcessingStatus").mockResolvedValue({
      job_id:"test",filename:"test.mp4",original_filename:"test.mp4",media_kind:"video",
      recipe_title:"Dadi Halwa",cook_name:null,language:"Hindi",mode:"demo",status:"completed",
      current_stage:"completed",progress_percent:100,status_message:"Ready",stages:[],
      error_message:null,recipe_id:"test",created_at:"",updated_at:""
    });
    renderAt("/studio/test");
    await user.click(await screen.findByRole("button",{name:"Next moment"}));
    expect(screen.getByText(/Ab thoda sa ghee/)).toBeInTheDocument();
    await user.click(screen.getByRole("button",{name:"AWS workflow"}));
    expect(screen.getByText("2 linked frames")).toBeVisible();
    await user.click(screen.getByRole("button",{name:"Cook along"}));
    await user.type(screen.getByLabelText("Fresh Red Carrots amount"),"1 bowl");
    await user.click(screen.getByRole("button",{name:"Save changes"}));
    expect(save.mock.calls[0][1].ingredients?.[0]).toMatchObject({quantity:"1 bowl",source:"user"});
  });

  it('renders Landing Page with required hero headline, CTAs, and Demo Mode badge', async () => {
    renderAt('/');
    expect(
      screen.getByText('Every Family Has a Recipe Worth Remembering.')
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Preserve Your First Recipe/i })).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /Explore Recipes/i }).length).toBeGreaterThan(0);

    await waitFor(() => {
      expect(screen.getAllByText(/DEMO MODE/i).length).toBeGreaterThan(0);
    });
    const halwaItems = await screen.findAllByText("Grandmother's Gajar Ka Halwa");
    expect(halwaItems.length).toBeGreaterThan(0);
  });

  it('validates upload form and runs upload -> process -> navigation workflow', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'uploadCookingMedia').mockResolvedValue({
      job_id: 'job-123',
      filename: 'test.wav',
      original_filename: 'test.wav',
      media_kind: 'audio',
      file_size_bytes: 2048,
      recipe_title: 'Dadi Halwa',
      cook_name: 'Dadi Ji',
      language: 'Hindi',
      cuisine: 'North Indian',
      description: null,
      mode: 'demo',
      status: 'uploaded',
      current_stage: 'uploading_media',
      created_at: new Date().toISOString(),
    });
    vi.spyOn(apiClient, 'startProcessingJob').mockResolvedValue({
      job_id: 'job-123',
      status: 'processing',
    });

    const completedStatus: ProcessingStatus = {
      job_id: 'job-123',
      filename: 'test.wav',
      original_filename: 'test.wav',
      media_kind: 'audio',
      recipe_title: 'Dadi Halwa',
      cook_name: 'Dadi Ji',
      language: 'Hindi',
      mode: 'demo',
      status: 'completed',
      current_stage: 'completed',
      progress_percent: 100,
      status_message: 'Recipe ready for review and preservation.',
      stages: [
        { key: 'uploading_media', label: 'Uploading media', status: 'completed', message: 'Done', updated_at: null },
        { key: 'extracting_audio', label: 'Extracting audio', status: 'skipped', message: 'Audio file', updated_at: null },
        { key: 'transcribing_conversation', label: 'Transcribing conversation', status: 'completed', message: 'Done', updated_at: null },
        { key: 'analyzing_cooking_visuals', label: 'Analyzing cooking visuals', status: 'skipped', message: 'No visuals', updated_at: null },
        { key: 'extracting_ingredients', label: 'Extracting ingredients', status: 'completed', message: 'Done', updated_at: null },
        { key: 'generating_recipe', label: 'Generating recipe', status: 'completed', message: 'Done', updated_at: null },
        { key: 'preparing_final_recipe', label: 'Preparing final recipe', status: 'completed', message: 'Done', updated_at: null },
      ],
      error_message: null,
      recipe_id: 'demo-gajar-ka-halwa',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    const mockTrans: TranscriptionInfo = {
      job_id: 'job-123',
      recipe_title: 'Dadi Halwa',
      language: 'Hindi',
      mode: 'demo',
      transcript: 'Gajar ko kaddukas karein.',
      segments: [],
      transcription_job_name: 'demo-job',
      warnings: [],
    };
    vi.spyOn(apiClient, 'fetchProcessingStatus').mockResolvedValue(completedStatus);
    vi.spyOn(apiClient, 'fetchJobTranscription').mockResolvedValue(mockTrans);

    renderAt('/upload');

    const fileInput = screen.getByLabelText(/Upload cooking media file/i) as HTMLInputElement;
    const sampleAudio = new File(['RIFF0000WAVE'], 'dadi_story.wav', { type: 'audio/wav' });
    await user.upload(fileInput, sampleAudio);

    await user.type(screen.getByLabelText(/Recipe Name/i), 'Dadi Halwa');
    await user.click(screen.getByRole('button', { name: /Preserve This Recipe/i }));

    expect(await screen.findByText(/Review & Approve Generated Recipe/i)).toBeInTheDocument();
    expect(screen.getByText(/Gajar ko kaddukas karein\./i)).toBeInTheDocument();
  });

  it('supports Recipe Review editing, saving, and PDF download', async () => {
    const user = userEvent.setup();
    const updateSpy = vi.spyOn(apiClient, 'updateRecipe').mockResolvedValue({
      ...MOCK_RECIPE,
      is_approved: true,
    });
    const pdfSpy = vi.spyOn(apiClient, 'downloadRecipePdf').mockResolvedValue();

    renderAt('/recipes/demo-gajar-ka-halwa/review');

    expect(await screen.findByDisplayValue("Grandmother's Gajar Ka Halwa")).toBeInTheDocument();

    const pdfBtn = screen.getByRole('button', { name: /Download PDF/i });
    await user.click(pdfBtn);
    expect(pdfSpy).toHaveBeenCalledWith('demo-gajar-ka-halwa', "Grandmother's Gajar Ka Halwa");

    const approveBtn = screen.getByRole('button', { name: /Approve & Save Recipe/i });
    await user.click(approveBtn);
    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalled();
    });
  });

  it('supports Explore Recipes filtering and Recipe Details checklist', async () => {
    const user = userEvent.setup();
    renderAt('/explore');

    const halwaItems = await screen.findAllByText("Grandmother's Gajar Ka Halwa");
    expect(halwaItems.length).toBeGreaterThan(0);

    await user.selectOptions(screen.getByLabelText(/Filter by language/i), 'Marathi');
    await waitFor(() => {
      expect(apiClient.fetchRecipes).toHaveBeenCalledWith(
        expect.objectContaining({ language: 'Marathi' })
      );
    });

    await user.click(screen.getByRole('button', { name: 'Traditional Dessert' }));
    await waitFor(() => {
      expect(apiClient.fetchRecipes).toHaveBeenCalledWith(
        expect.objectContaining({ category: 'Traditional Dessert' })
      );
    });
  });

  it('toggles Recipe Details ingredient checklist, Audio-Visual Timeline, and opens Share modal', async () => {
    const user = userEvent.setup();
    const shareSpy = vi.spyOn(apiClient, 'shareRecipe').mockResolvedValue({
      recipe_id: 'demo-gajar-ka-halwa',
      share_token: 'tok-xyz-123',
      share_path: '/share/tok-xyz-123',
    });
    const pdfSpy = vi.spyOn(apiClient, 'downloadRecipePdf').mockResolvedValue();

    renderAt('/recipes/demo-gajar-ka-halwa');

    // Verify Audio + Visual Timeline, Verification Panel, Family Memory & Transcript Viewer
    expect(await screen.findByText(/Synchronized Speech & Gesture Timeline/i)).toBeInTheDocument();
    expect(await screen.findByText("Grandmother's Special Touch")).toBeInTheDocument();
    expect(await screen.findByText(/Evidence & Verification Status/i)).toBeInTheDocument();
    expect(await screen.findByText(/Preserved Cultural Expressions/i)).toBeInTheDocument();
    const step2Btn = screen.getByRole('button', { name: /Add a small amount of ghee/i });
    await user.click(step2Btn);
    expect(screen.getByText(/ACTIVE MOMENT · STEP 2/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Spoon measurement/i).length).toBeGreaterThan(0);

    const ingredientBtn = screen.getByRole('button', { name: /Fresh Red Carrots/i });
    await user.click(ingredientBtn);
    expect(ingredientBtn.className).toContain('opacity-65');

    const shareBtn = screen.getByRole('button', { name: /^Share$/i });
    await user.click(shareBtn);

    await waitFor(() => {
      expect(shareSpy).toHaveBeenCalledWith('demo-gajar-ka-halwa');
    });
    expect(pdfSpy).not.toHaveBeenCalled();
    expect(await screen.findByText('Share Heirloom Recipe')).toBeInTheDocument();
    expect(screen.getByDisplayValue(/\/share\/tok-xyz-123/)).toBeInTheDocument();
  });

  it('renders Dashboard and About pages cleanly', async () => {
    renderAt('/dashboard');
    expect(await screen.findByText(/Namaste, Family Kitchen Archive/i)).toBeInTheDocument();

    renderAt('/about');
    expect(await screen.findByText(/Traditional Knowledge Preservation/i)).toBeInTheDocument();
  });
});
