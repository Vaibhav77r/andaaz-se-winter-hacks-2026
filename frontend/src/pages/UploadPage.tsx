import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileAudio,
  FileImage,
  FileVideo,
  Info,
  Sparkles,
  UploadCloud,
  X,
} from 'lucide-react';
import {
  fetchSampleDemoAudioFile,
  fetchSampleDemoVideoFile,
  getApiErrorMessage,
  startProcessingJob,
  uploadCookingMedia,
} from '../api/client';
import { useAppContext } from '../context/AppContext';
import { useToast } from '../context/ToastContext';

const ALLOWED_EXTENSIONS = ['mp4', 'mov', 'mp3', 'wav', 'm4a', 'jpg', 'jpeg', 'png'];
const MAX_SIZE_MB = 200;

function detectKind(filename: string): 'video' | 'audio' | 'image' | null {
  const ext = filename.split('.').pop()?.toLowerCase() ?? '';
  if (['mp4', 'mov'].includes(ext)) return 'video';
  if (['mp3', 'wav', 'm4a'].includes(ext)) return 'audio';
  if (['jpg', 'jpeg', 'png'].includes(ext)) return 'image';
  return null;
}

export function UploadPage() {
  const navigate = useNavigate();
  const { health } = useAppContext();
  const { showToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [mediaKind, setMediaKind] = useState<'video' | 'audio' | 'image' | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [recipeName, setRecipeName] = useState('');
  const [cookName, setCookName] = useState('');
  const [language, setLanguage] = useState('Hindi');
  const [cuisine, setCuisine] = useState('');
  const [description, setDescription] = useState('');

  const [uploadProgress, setUploadProgress] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [loadingSample, setLoadingSample] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const attachFile = (file: File) => {
    setValidationError(null);
    const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      const msg = `Unsupported format '.${ext || 'unknown'}'. Please upload MP4, MOV, MP3, WAV, M4A, JPG, JPEG, or PNG.`;
      setValidationError(msg);
      showToast('Unsupported File', 'error', msg);
      return;
    }
    if (file.size <= 0) {
      const msg = 'The selected file is empty.';
      setValidationError(msg);
      showToast('Empty File', 'error', msg);
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      const msg = `File exceeds the ${MAX_SIZE_MB} MB upload limit.`;
      setValidationError(msg);
      showToast('File Too Large', 'error', msg);
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setMediaKind(detectKind(file.name));
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) attachFile(file);
  };

  const handleLoadSampleDemo = async (kind: 'audio' | 'video') => {
    setLoadingSample(true);
    try {
      const sampleFile =
        kind === 'video' ? await fetchSampleDemoVideoFile() : await fetchSampleDemoAudioFile();
      attachFile(sampleFile);
      if (!recipeName.trim()) setRecipeName("Grandma's Gajar Ka Halwa");
      if (!cookName.trim()) setCookName('Dadi Ji');
      setLanguage(kind==='video'?'English':'Hindi');
      if (!cuisine.trim()) setCuisine('North Indian');
      if (!description.trim()) {
        setDescription(
          kind === 'video'
            ? 'Multi-stage sample cooking video demonstrating speech-aligned frames, ghee spoon pour, simmering, and garnish.'
            : 'Sample family recording demonstrating verbal Hindi instructions and sensory cues.'
        );
      }
      showToast(
        kind === 'video' ? 'Sample Demo Video Loaded' : 'Sample Demo Audio Loaded',
        'success',
        'Ready to run the full upload & audio-visual AI pipeline.'
      );
    } catch (err) {
      showToast('Sample Unavailable', 'error', getApiErrorMessage(err));
    } finally {
      setLoadingSample(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!selectedFile) {
      setValidationError('Please select or drop a cooking video, audio recording, or image.');
      return;
    }
    if (!recipeName.trim()) {
      setValidationError('Please enter a recipe title.');
      return;
    }

    if (health?.ec2_hosted && !window.confirm("Send this file to your private AWS EC2 server for storage and processing? Only continue with permission.")) return;
    setSubmitting(true);
    setUploadProgress(5);

    try {
      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('recipe_name', recipeName.trim());
      formData.append('language', language);
      if (cookName.trim()) formData.append('cook_name', cookName.trim());
      if (cuisine.trim()) formData.append('cuisine', cuisine.trim());
      if (description.trim()) formData.append('description', description.trim());

      const uploaded = await uploadCookingMedia(formData, (pct) => setUploadProgress(pct));
      showToast('Media Uploaded', 'success', 'Starting AI preservation pipeline...');
      await startProcessingJob(uploaded.job_id);
      navigate(mediaKind==='video'?`/studio/${uploaded.job_id}`:`/process/${uploaded.job_id}`);
    } catch (err) {
      const msg = getApiErrorMessage(err, 'Failed to upload cooking media.');
      setValidationError(msg);
      showToast('Upload Failed', 'error', msg);
      setSubmitting(false);
      setUploadProgress(0);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
            Step 1 · Capture Family Memory
          </span>
          <h1 className="font-editorial mt-2 text-4xl font-bold text-[#29231F] sm:text-5xl">
            Preserve a Traditional Recipe
          </h1>
          <p className="mt-2 text-sm text-[#5F544D]">
            Upload a cooking video, voice recording, or dish photo. We will keep your media private
            and extract ingredients, steps, and family wisdom without inventing omitted quantities.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => handleLoadSampleDemo('video')}
            disabled={loadingSample || submitting}
            className="inline-flex items-center gap-2 rounded-xl border border-[#A65D3F]/40 bg-[#FAF7F0] px-4 py-2.5 text-xs font-semibold text-[#7B432B] transition hover:bg-[#F3ECE1]"
          >
            <FileVideo className="h-4 w-4 text-[#A65D3F]" />
            {loadingSample ? 'Loading...' : 'Load Sample Demo Video'}
          </button>
          <button
            type="button"
            onClick={() => handleLoadSampleDemo('audio')}
            disabled={loadingSample || submitting}
            className="inline-flex items-center gap-2 rounded-xl border border-[#D9B99B] bg-white px-4 py-2.5 text-xs font-semibold text-[#7B432B] transition hover:bg-[#F3ECE1]"
          >
            <Sparkles className="h-4 w-4 text-[#A65D3F]" />
            {loadingSample ? 'Loading...' : 'Load Sample Demo Audio'}
          </button>
        </div>
      </div>

      {health?.mode === 'demo' && (
        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-[#D9B99B] bg-[#F3ECE1] p-4 text-xs text-[#5F544D]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#A65D3F]" />
          <p>
            <strong>Local processing.</strong> Video uses the Strands workflow. Audio-only and photo previews here use simulated text and sample recipes.
            Configure AWS credentials with <code className="font-mono">APP_MODE=live</code> for
            live Amazon S3, Transcribe, and Bedrock.
          </p>
        </div>
      )}

      <form onSubmit={handleSubmit} className="editorial-card mt-8 rounded-3xl p-6 sm:p-8">
        {/* Drag-and-Drop Zone */}
        <div>
          <label className="block text-sm font-semibold text-[#29231F]">
            Cooking Media File <span className="text-[#A65D3F]">*</span>
          </label>
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            onClick={() => !selectedFile && fileInputRef.current?.click()}
            className={`mt-2 rounded-2xl border-2 border-dashed p-6 text-center transition ${
              dragActive
                ? 'border-[#A65D3F] bg-[#F3ECE1]/80'
                : selectedFile
                  ? 'border-[#D9B99B] bg-[#FAF7F0]'
                  : 'cursor-pointer border-[#D9B99B] bg-[#FAF7F0]/60 hover:border-[#A65D3F]'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              aria-label="Upload cooking media file"
              accept=".mp4,.mov,.mp3,.wav,.m4a,.jpg,.jpeg,.png"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) attachFile(f);
              }}
              className="hidden"
            />

            {!selectedFile ? (
              <div className="py-4">
                <UploadCloud className="mx-auto h-10 w-10 text-[#A65D3F]" />
                <p className="mt-3 text-sm font-semibold text-[#29231F]">
                  Drag and drop your video, audio, or photo here
                </p>
                <p className="mt-1 text-xs text-[#81766D]">
                  Supports MP4, MOV, MP3, WAV, M4A, JPG, JPEG, PNG · Max {MAX_SIZE_MB} MB
                </p>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    fileInputRef.current?.click();
                  }}
                  className="mt-4 rounded-xl border border-[#D9B99B] bg-white px-4 py-2 text-xs font-semibold text-[#29231F] hover:bg-[#F3ECE1]"
                >
                  Browse Files
                </button>
              </div>
            ) : (
              <div className="text-left">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#A65D3F]/10 text-[#A65D3F]">
                      {mediaKind === 'video' ? (
                        <FileVideo className="h-5 w-5" />
                      ) : mediaKind === 'audio' ? (
                        <FileAudio className="h-5 w-5" />
                      ) : (
                        <FileImage className="h-5 w-5" />
                      )}
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-[#29231F]">{selectedFile.name}</p>
                      <p className="text-xs text-[#81766D]">
                        {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB ·{' '}
                        <span className="capitalize">{mediaKind}</span>
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-label="Remove selected file"
                    onClick={() => {
                      if (previewUrl) URL.revokeObjectURL(previewUrl);
                      setSelectedFile(null);
                      setPreviewUrl(null);
                      setMediaKind(null);
                    }}
                    className="rounded-xl p-2 text-[#81766D] hover:bg-white hover:text-[#29231F]"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                {previewUrl && mediaKind === 'video' && (
                  <video
                    src={previewUrl}
                    controls
                    className="mt-4 max-h-64 w-full rounded-xl bg-black"
                  />
                )}
                {previewUrl && mediaKind === 'audio' && (
                  <audio src={previewUrl} controls className="mt-4 w-full" />
                )}
                {previewUrl && mediaKind === 'image' && (
                  <img
                    src={previewUrl}
                    alt="Selected recipe preview"
                    className="mt-4 max-h-64 w-full rounded-xl object-contain"
                  />
                )}
              </div>
            )}
          </div>
        </div>

        {/* Metadata Inputs */}
        <div className="mt-6 grid gap-5 sm:grid-cols-2">
          <div>
            <label htmlFor="recipe-name" className="block text-sm font-semibold text-[#29231F]">
              Recipe Name <span className="text-[#A65D3F]">*</span>
            </label>
            <input
              id="recipe-name"
              type="text"
              required
              value={recipeName}
              onChange={(e) => setRecipeName(e.target.value)}
              placeholder="e.g., Grandma's Gajar Ka Halwa"
              className="mt-1.5 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-[#A65D3F] focus:bg-white"
            />
          </div>

          <div>
            <label htmlFor="language-select" className="block text-sm font-semibold text-[#29231F]">
              Original Spoken Language <span className="text-[#A65D3F]">*</span>
            </label>
            <select
              id="language-select"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-[#A65D3F] focus:bg-white"
            >
              <option value="Hindi">Hindi (हिन्दी)</option>
              <option value="Marathi">Marathi (मराठी)</option>
              <option value="English">English</option>
            </select>
          </div>

          <div>
            <label htmlFor="cook-name" className="block text-sm font-semibold text-[#29231F]">
              Cook&apos;s Name <span className="text-xs font-normal text-[#81766D]">(Optional)</span>
            </label>
            <input
              id="cook-name"
              type="text"
              value={cookName}
              onChange={(e) => setCookName(e.target.value)}
              placeholder="e.g., Dadi Ji, Aaji, Mom"
              className="mt-1.5 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-[#A65D3F] focus:bg-white"
            />
          </div>

          <div>
            <label htmlFor="cuisine-input" className="block text-sm font-semibold text-[#29231F]">
              Cuisine / Regional Origin{' '}
              <span className="text-xs font-normal text-[#81766D]">(Optional)</span>
            </label>
            <input
              id="cuisine-input"
              type="text"
              value={cuisine}
              onChange={(e) => setCuisine(e.target.value)}
              placeholder="e.g., North Indian, Maharashtrian"
              className="mt-1.5 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-[#A65D3F] focus:bg-white"
            />
          </div>
        </div>

        <div className="mt-5">
          <label htmlFor="recipe-desc" className="block text-sm font-semibold text-[#29231F]">
            Short Family Story or Context{' '}
            <span className="text-xs font-normal text-[#81766D]">(Optional)</span>
          </label>
          <textarea
            id="recipe-desc"
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="When does your family make this dish? Any special occasion or memory?"
            className="mt-1.5 w-full rounded-xl border border-[#D9B99B] bg-[#FAF7F0]/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-[#A65D3F] focus:bg-white"
          />
        </div>

        {validationError && (
          <div
            role="alert"
            className="mt-5 rounded-xl border border-red-200 bg-[#FDF3F2] px-4 py-3 text-sm text-[#7D241C]"
          >
            {validationError}
          </div>
        )}

        {submitting && (
          <div className="mt-5">
            <div className="flex justify-between text-xs font-semibold text-[#5F544D]">
              <span>Uploading private media...</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-[#EFE6D8]">
              <div
                className="h-full rounded-full bg-[#A65D3F] transition-all duration-300"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        <div className="mt-7 flex items-center justify-end gap-4">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-2xl bg-[#A65D3F] px-7 py-3.5 text-base font-semibold text-white shadow-md transition hover:bg-[#8C4A30] disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            {submitting ? 'Uploading & Starting AI...' : 'Preserve This Recipe'}
          </button>
        </div>
      </form>
    </div>
  );
}
