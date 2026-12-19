import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Camera,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleStop,
  Cloud,
  Download,
  Film,
  FolderOpen,
  Network,
  Play,
  Printer,
  RefreshCw,
  Soup,
  Upload,
  X,
  Eye,
  Mic,
} from "lucide-react";
import { useAppContext } from "../context/AppContext";
import {
  fetchProcessingStatus,
  fetchRecipe,
  fetchSampleDemoVideoFile,
  getApiErrorMessage,
  startProcessingJob,
  updateRecipe,
  uploadCookingMedia,
} from "../api/client";
import type {
  Recipe,
  ProcessingStatus,
  Ingredient,
  CookingStep,
} from "../types/recipe";
import "./studio.css";

const pad = (n: number) => String(n).padStart(2, "0");
function clock(v?: number | null) {
  const n = Math.floor(v ?? 0);
  return pad(Math.floor(n / 60)) + ":" + pad(n % 60);
}
const tabs = ["Moments", "Cook along", "AWS workflow"];
export function Studio() {
  const { id } = useParams();
  const { health } = useAppContext();
  return (
    <div className="kitchen">
      <header>
        <div className="wrap bar">
          <Link className="brand" to="/studio">
            <b>
              <Soup />
            </b>
            Andaaz Se
          </Link>
          <nav>
            <Link to="/explore">
              <BookOpen size={17} />
              Cookbook
            </Link>
            <Link to="/upload" className="wide">
              Audio & photos
            </Link>
            <span className="mode">
              <i />
              {!health
                ? "Connecting"
                : health.mode === "live"
                  ? "AWS cloud"
                  : health.ec2_hosted ? "EC2 · Strands" : "Local · Strands"}
            </span>
          </nav>
        </div>
      </header>
      <main className="wrap">
        {id ? <Result key={id} id={id} /> : <Capture />}
      </main>
    </div>
  );
}
function Capture() {
  const { health, loadingHealth, refreshHealth } = useAppContext();
  const navigate = useNavigate();
  const [file, setFile] = useState<File | null>(null),
    [source, setSource] = useState(""),
    [busy, setBusy] = useState(""),
    [error, setError] = useState("");
  const [title, setTitle] = useState(""),
    [cook, setCook] = useState(""),
    [lang, setLang] = useState("Hindi");
  const [recording, setRecording] = useState(false),
    [seconds, setSeconds] = useState(0);
  const player = useRef<HTMLVideoElement>(null),
    picker = useRef<HTMLInputElement>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const live = health?.mode === "live";
  useEffect(() => {
    if (!file) {
      setSource("");
      return;
    }
    const url = URL.createObjectURL(file);
    setSource(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(
    () => () => {
      const r = recorder.current;
      if (r) {
        r.onstop = null;
        if (r.state !== "inactive") r.stop();
        r.stream.getTracks().forEach((t) => t.stop());
      }
    },
    [],
  );
  useEffect(() => {
    if (!recording) return;
    const h = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(h);
  }, [recording]);
  useEffect(() => {
    if (seconds >= 590 && recorder.current?.state === "recording")
      recorder.current.stop();
  }, [seconds]);
  function attach(f: File) {
    if (
      !/\.(mp4|webm|mov)$/i.test(f.name) ||
      !f.size ||
      f.size > 200 * 1024 * 1024
    ) {
      setError("Choose a valid MP4, MOV or WebM under 200 MB.");
      return;
    }
    setError("");
    setFile(f);
  }
  async function record() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError(
        "Camera access needs localhost or HTTPS in a recent browser. You can also upload a video.",
      );
      return;
    }
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } },
      });
      if (!player.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const mime = [
        "video/webm;codecs=vp8,opus",
        "video/mp4",
        "video/webm",
      ].find((t) => MediaRecorder.isTypeSupported(t));
      const r = new MediaRecorder(stream, {
        mimeType: mime,
        videoBitsPerSecond: 1600000,
      });
      const parts: Blob[] = [];
      recorder.current = r;
      r.ondataavailable = (e) => {
        if (e.data.size) parts.push(e.data);
      };
      r.onstop = () => {
        r.stream.getTracks().forEach((t) => t.stop());
        if (player.current) {
          player.current.srcObject = null;
          player.current.muted = false;
        }
        setRecording(false);
        recorder.current = null;
        const fmt = r.mimeType.includes("mp4") ? "mp4" : "webm";
        attach(new File(parts, "kitchen." + fmt, { type: "video/" + fmt }));
      };
      setSeconds(0);
      setRecording(true);
      player.current.srcObject = stream;
      player.current.muted = true;
      await player.current.play();
      r.start(1000);
    } catch {
      stream?.getTracks().forEach((t) => t.stop());
      setRecording(false);
      setError("Allow the camera and microphone, or choose a saved clip.");
    }
  }
  async function submit(sample = false) {
    if (!sample && (!file || !title.trim())) {
      setError("Select a video and give your recipe a name.");
      return;
    }
    if (!sample && !live && !health?.local_models) {
      setError(
        health?.ec2_hosted
          ? "Check model installation on your EC2 instance before processing a new video."
          : "Run Install-Models.bat and restart before processing a new video.",
      );
      return;
    }
    if (
      live &&
      !window.confirm(
        "Send the selected video, its audio and frames to your configured AWS account for processing? AWS charges may apply.",
      )
    )
      return;
    if (health?.ec2_hosted && !live && !sample &&
        !window.confirm("Send this recording to your private AWS EC2 server for storage and processing? Only continue with the cook’s permission.")) return;
    setBusy("Opening video…");
    setError("");
    try {
      const f = sample ? await fetchSampleDemoVideoFile() : file!;
      const data = new FormData();
      data.append("file", f);
      data.append("recipe_name", sample ? "Gajar ka halwa" : title.trim());
      data.append("language", sample ? "English" : lang);
      if (!sample && cook.trim()) data.append("cook_name", cook.trim());
      if (sample)
        data.append(
          "description",
          "A winter cooking story · Illustrated example with a synthetic voice.",
        );
      const job = await uploadCookingMedia(data, (v) =>
        setBusy("Uploading " + v + "%"),
      );
      setBusy("Starting Strands…");
      await startProcessingJob(job.job_id);
      navigate("/studio/" + job.job_id);
    } catch (e) {
      setError(getApiErrorMessage(e));
      setBusy("");
    }
  }
  const disabled = !!busy || !health;
  return (
    <section className="capture">
      <div className="intro">
        <p className="kicker">The winter kitchen &nbsp; / &nbsp; 01</p>
        <h1>
          How much is
          <br />
          <em>“thoda sa”?</em>
        </h1>
        <p className="lead">
          Record Dadi making gajar ka halwa. Match her words to the pinch, the
          pour and the moment the carrots are ready for milk.
        </p>
        <div className="buttons">
          {!file && !recording && (
            <>
              <button className="solid" disabled={disabled} onClick={record}>
                <Camera />
                Record video
              </button>
              <button
                disabled={disabled}
                onClick={() => picker.current?.click()}
              >
                <Upload />
                Upload video
              </button>
            </>
          )}
          {recording && (
            <button className="solid" onClick={() => recorder.current?.stop()}>
              <CircleStop />
              Stop recording · {clock(seconds)}
            </button>
          )}
        </div>
        <input
          hidden
          ref={picker}
          type="file"
          accept=".mov,.webm,.mp4"
          onChange={(e) => {
            if (e.target.files?.[0]) attach(e.target.files[0]);
            e.target.value = "";
          }}
        />
        {file ? (
          <form
            className="fields"
            onSubmit={(e) => {
              e.preventDefault();
              void submit();
            }}
          >
            <label>
              Recipe name
              <input
                value={title}
                maxLength={200}
                required
                placeholder="Gajar ka halwa"
                onChange={(e) => setTitle(e.target.value)}
              />
            </label>
            <div className="two">
              <label>
                Cook (optional)
                <input
                  value={cook}
                  maxLength={120}
                  placeholder="Dadi"
                  onChange={(e) => setCook(e.target.value)}
                />
              </label>
              <label>
                Spoken language
                <select value={lang} onChange={(e) => setLang(e.target.value)}>
                  {["Hindi", "Marathi", "English"].map((l) => (
                    <option key={l}>{l}</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="buttons">
              <button className="solid" disabled={disabled}>
                {busy || "Build recipe"}
                <ArrowRight />
              </button>
              <button
                type="button"
                disabled={!!busy}
                onClick={() => {
                  setFile(null);
                  setError("");
                }}
              >
                <X />
                Remove
              </button>
            </div>
          </form>
        ) : (
          <p className="quiet">
            MP4, MOV or WebM · Up to 10 minutes and 200 MB
          </p>
        )}
        <p className="privacy">
          <Cloud size={17} />
          {live
            ? "With the cook’s permission, send media to your AWS bucket and Amazon Transcribe."
            : health?.ec2_hosted
              ? "Ask the cook first. Your video is sent to and stored on your private EC2 server."
              : "Ask the cook first. Videos stay on this computer."}
        </p>
        {!live && health && !health.local_models && (
          <p className="notice">
            {health.ec2_hosted
              ? "Only sample captions are available. Check the model installation on EC2."
              : "Sample captions and frame labels are available offline. Run Install-Models.bat and restart for automatic analysis of your own videos."}
          </p>
        )}
        {!health && !loadingHealth && (
          <button onClick={refreshHealth}>Reconnect to API</button>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </div>
      <div
        className="feature"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          if (!busy && !recording && e.dataTransfer.files[0])
            attach(e.dataTransfer.files[0]);
        }}
      >
        <div className="window">
          <video
            ref={player}
            key={source || "example"}
            playsInline
            controls={!recording}
            preload="metadata"
            src={source || "/api/demo/sample-video"}
            poster={!file && !recording ? "/images/gajar-halwa.jpg" : undefined}
          />
          <span className="tag">
            {recording
              ? "● Recording"
              : file
                ? "Your recording"
                : "44 sec  /  Illustrated example"}
          </span>
        </div>
        {!file && !recording ? (
          <div className="caption">
            <div>
              <h2>Gajar ka halwa</h2>
              <small>English · Synthetic narration</small>
            </div>
            <button
              disabled={disabled}
              className="dark"
              onClick={() => submit(true)}
            >
              {busy || "Try sample"}
              <ArrowRight />
            </button>
          </div>
        ) : (
          <div className="caption">
            <p>
              {recording
                ? "Keep the cook’s hands and the pan in view."
                : file?.name}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
function Result({ id }: { id: string }) {
  const [recipe, setRecipe] = useState<Recipe | null>(null),
    [progress, setProgress] = useState<ProcessingStatus | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let alive = true,
      timer = 0;
    async function poll() {
      try {
        const p = await fetchProcessingStatus(id);
        if (!alive) return;
        setProgress(p);
        if (p.status === "failed")
          setError(p.error_message || "This clip could not be processed.");
        else if (p.status === "completed") {
          const r = await fetchRecipe(id);
          if (alive) setRecipe(r);
        } else timer = window.setTimeout(poll, 1100);
      } catch (e) {
        if (alive) setError(getApiErrorMessage(e));
      }
    }
    poll();
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [id]);
  if (recipe && !recipe.steps.length)
    return (
      <div className="wait">
        There are no saved steps.{" "}
        <Link to={"/recipes/" + recipe.id + "/review"}>Edit recipe</Link>
      </div>
    );
  if (recipe) return <Review initial={recipe} />;
  return (
    <section className="wait">
      <p className="kicker">AWS open source · Strands Agents</p>
      <h1>{error ? "Check this clip" : "Building your recipe"}</h1>
      <p aria-live="polite">
        {error || progress?.status_message || "Opening your recording…"}
      </p>
      {!error && <progress max={100} value={progress?.progress_percent || 2} />}
      {progress?.stages.map((s) => (
        <div key={s.key} className="line">
          <span>{s.label}</span>
          <small>{s.status.replace("_", " ")}</small>
        </div>
      ))}
      {error && (
        <div className="buttons">
          <Link to="/studio">New recording</Link>
          <button onClick={() => window.location.reload()}>Refresh</button>
        </div>
      )}
    </section>
  );
}
function Review({ initial }: { initial: Recipe }) {
  const [r, setR] = useState(initial),
    [idx, setIdx] = useState(0),
    [tab, setTab] = useState(0),
    [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const video = useRef<HTMLVideoElement>(null),
    replaying = useRef(false);
  const step = r.steps[idx],
    summary = r.confidence_summary,
    flow = summary.workflow;
  const start = step.speech_start ?? step.timestamp_seconds ?? 0,
    end = step.speech_end ?? start + 3;
  const frames = r.visual_cues.filter(
    (c) =>
      c.frame_url &&
      c.timestamp_seconds != null &&
      c.timestamp_seconds >= start &&
      c.timestamp_seconds < end,
  );
  const [done, setDone] = useState<number[]>([]);
  useEffect(() => {
    document
      .querySelector(".strip button[aria-pressed=true]")
      ?.scrollIntoView?.({ inline: "nearest", block: "nearest" });
  }, [idx, tab]);
  const missing = r.ingredients.filter((i) => !i.quantity);
  useEffect(() => {
    if (video.current && tab === 0) {
      replaying.current = false;
      video.current.pause();
      video.current.currentTime = step.timestamp_seconds ?? start;
    }
  }, [idx, tab, step.timestamp_seconds]);
  const edit = (patch: Partial<Recipe>) => {
    setDirty(true);
    setMessage("");
    setR({ ...r, ...patch });
  };
  const change = (patch: Partial<CookingStep>) =>
    edit({
      steps: r.steps.map((s, n) => (n === idx ? { ...s, ...patch } : s)),
    });
  const ingredient = (n: number, patch: Partial<Ingredient>) =>
    edit({
      ingredients: r.ingredients.map((i, k) =>
        k === n ? { ...i, ...patch, source: "user" } : i,
      ),
    });
  async function save() {
    if (r.steps.some((s) => !s.instruction.trim())) {
      setMessage("Every step needs an instruction.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const saved = await updateRecipe(r.id, {
        steps: r.steps,
        ingredients: r.ingredients,
        uncertainties: missing.map(
          (i) => "Confirm the amount of " + i.name + ".",
        ),
        is_approved: false,
      });
      setR(saved);
      setDirty(false);
      setMessage("Saved to cookbook");
    } catch (e) {
      setMessage(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  function replay() {
    if (video.current) {
      replaying.current = true;
      video.current.currentTime = start;
      video.current
        .play()
        .catch(() => setMessage("Use the player controls to replay."));
    }
  }
  function download() {
    const data = JSON.stringify(
      {
        title: r.title,
        cook: r.cook_name,
        language: r.language,
        ingredients: r.ingredients,
        steps: r.steps.map(({ frame_url, ...s }) => s),
        tips: r.family_tips,
      },
      null,
      2,
    );
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([data], { type: "application/json" }),
    );
    a.download = "andaaz-se-recipe.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  const trace = flow?.nodes ?? [];
  return (
    <section className="review">
      <div className="sectionTop">
        <div>
          <p className="kicker">
            {flow?.sample
              ? "Illustrated example · Synthetic voice"
              : r.cook_name || "Your kitchen"}{" "}
            &nbsp; / &nbsp; {r.language}
          </p>
          <h1>{r.title}</h1>
        </div>
        <div className="buttons tools">
          {message && <small role="status">{message}</small>}
          <Link to="/studio">
            <RefreshCw />
            New clip
          </Link>
          <button className="solid" disabled={busy} onClick={save}>
            <Check />
            {busy ? "Saving…" : dirty ? "Save changes" : "Save recipe"}
          </button>
        </div>
      </div>
      <div className="tabs">
        {tabs.map((t, n) => (
          <button key={t} aria-pressed={tab === n} onClick={() => setTab(n)}>
            {n === 0 ? <Film /> : n === 1 ? <BookOpen /> : <Network />}
            {t}
          </button>
        ))}
      </div>
      {tab === 0 && (
        <>
          <div className="strip">
            {r.steps.map((s, i) => (
              <button
                key={i}
                onClick={() => setIdx(i)}
                aria-pressed={i === idx}
              >
                {s.frame_url ? <img src={s.frame_url} alt="" /> : <Mic />}
                <div>
                  <b>
                    {pad(i + 1)} · {s.stage || "Listen"}
                  </b>
                  <small>
                    {clock(s.speech_start ?? s.timestamp_seconds)}
                    {s.needs_measure ? " · Check amount" : ""}
                  </small>
                </div>
              </button>
            ))}
          </div>
          <div className="split">
            <div>
              <div className="window playback">
                <video
                  playsInline
                  controls
                  ref={video}
                  src={r.media_url || undefined}
                  poster={step.frame_url || undefined}
                  onLoadedMetadata={(e) => {
                    e.currentTarget.currentTime =
                      step.timestamp_seconds ?? start;
                  }}
                  onTimeUpdate={(e) => {
                    if (
                      replaying.current &&
                      !e.currentTarget.paused &&
                      e.currentTarget.currentTime >= end
                    ) {
                      replaying.current = false;
                      e.currentTarget.pause();
                    }
                  }}
                />
                <span className="tag">
                  Frame &nbsp;{clock(step.timestamp_seconds)}
                </span>
              </div>
              <div className="playbar">
                <button className="dark" onClick={replay}>
                  <Play />
                  Replay {clock(start)} – {clock(end)}
                </button>
                <div className="buttons">
                  <button
                    aria-label="Previous moment"
                    disabled={!idx}
                    onClick={() => setIdx(idx - 1)}
                  >
                    <ChevronLeft />
                  </button>
                  <button
                    aria-label="Next moment"
                    disabled={idx === r.steps.length - 1}
                    onClick={() => setIdx(idx + 1)}
                  >
                    <ChevronRight />
                  </button>
                </div>
              </div>
            </div>
            <div className="notes">
              <p className="kicker">
                <Mic />
                {summary.audio_clarity}
              </p>
              <blockquote>
                “
                {step.spoken_instruction || "No clear speech. Check the frame."}
                ”
              </blockquote>
              <div className="rule"></div>
              <p className="kicker">
                <Eye />
                {summary.visual_clarity} · suggested cue
              </p>
              <p className="look">
                {step.detected_action || "No matched frame"}
              </p>
              {frames.length > 1 && (
                <div className="options">
                  {frames.map((c) => (
                    <button
                      key={c.frame_url}
                      title={c.observation}
                      aria-pressed={step.frame_url === c.frame_url}
                      onClick={() =>
                        change({
                          frame_url: c.frame_url,
                          timestamp: c.timestamp,
                          timestamp_seconds: c.timestamp_seconds,
                          gesture_type: c.gesture_type,
                          stage: c.stage,
                          cooking_stage_code: c.cooking_stage_code,
                          detected_action: c.observation,
                          visual_cue: c.observation,
                          visibility: c.visibility,
                          confidence: c.confidence,
                          ai_interpretation: c.ai_interpretation,
                        })
                      }
                    >
                      <img src={c.frame_url!} alt="" />
                      {clock(c.timestamp_seconds)}
                    </button>
                  ))}
                </div>
              )}
              {step.needs_measure && (
                <p className="notice">
                  Check the amount. A gesture gives a clue, but the cook needs
                  to confirm it.
                </p>
              )}
              <label>
                Instruction for a first-time cook
                <textarea
                  rows={2}
                  value={step.instruction}
                  maxLength={1000}
                  onChange={(e) => change({ instruction: e.target.value })}
                />
              </label>
              <label>
                What to look for
                <input
                  value={step.visual_cue || ""}
                  maxLength={400}
                  onChange={(e) => change({ visual_cue: e.target.value })}
                />
              </label>
            </div>
          </div>
        </>
      )}
      {tab === 1 && (
        <div className="cookGrid">
          <aside>
            <h2>Ingredients</h2>
            <p className="quiet">
              Confirm amounts with the cook. Leave unknowns blank.
            </p>
            {r.ingredients.map((i, n) => (
              <label className="ingredient" key={n}>
                <span>
                  {i.name}
                  <small>
                    {i.source === "user"
                      ? "Your note"
                      : i.quantity
                        ? "Spoken"
                        : "Ask the cook"}
                  </small>
                </span>
                <input
                  aria-label={i.name + " amount"}
                  maxLength={60}
                  placeholder="Unspecified"
                  value={[i.quantity, i.unit].filter(Boolean).join(" ")}
                  onChange={(e) =>
                    ingredient(n, {
                      unit: null,
                      quantity: e.target.value || null,
                      status: e.target.value.trim()
                        ? "explicitly_mentioned"
                        : "needs_confirmation",
                    })
                  }
                />
                <span className="paper">
                  {[i.quantity, i.unit].filter(Boolean).join(" ") ||
                    "Check amount"}
                </span>
              </label>
            ))}
            <div className="buttons tools">
              <button onClick={() => window.print()}>
                <Printer />
                Print / PDF
              </button>
              <button onClick={download}>
                <Download />
                JSON
              </button>
            </div>
            <Link
              className="more tools"
              onClick={(e) => {
                if (
                  dirty &&
                  !confirm("Leave without saving your latest edits?")
                )
                  e.preventDefault();
              }}
              to={"/recipes/" + r.id + "/review"}
            >
              Edit saved ingredients & steps <ArrowRight size={15} />
            </Link>
          </aside>
          <div>
            <h2>
              Method{" "}
              <small>
                {done.length} / {r.steps.length} done
              </small>
            </h2>
            {r.family_tips.map((t) => (
              <p className="tip" key={t}>
                {t}
              </p>
            ))}
            {r.steps.map((s, i) => (
              <div className="method" key={i}>
                <input
                  type="checkbox"
                  aria-label={"Finish step " + (i + 1)}
                  checked={done.includes(i)}
                  onChange={() =>
                    setDone(
                      done.includes(i)
                        ? done.filter((n) => n !== i)
                        : [...done, i],
                    )
                  }
                />
                <div>
                  <b className={done.includes(i) ? "checked" : ""}>
                    {i + 1}. {s.instruction}
                  </b>
                  {s.visual_cue && s.visual_cue !== r.family_tips[0] && (
                    <small>{s.visual_cue}</small>
                  )}
                </div>
                <button
                  onClick={() => {
                    setIdx(i);
                    setTab(0);
                  }}
                >
                  <Play />
                  {clock(s.speech_start ?? s.timestamp_seconds)}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
      {tab === 2 && (
        <div className="flow">
          <div className="flowTop">
            <div>
              <p className="kicker">AWS open source · Python SDK {flow?.sdk}</p>
              <h2>Strands Agents</h2>
              <p>
                One graph connects speech, frames and ingredients. The final
                check flags missing amounts for review.
              </p>
            </div>
            <div className="run">
              <b>
                {trace.filter((n) => n.status === "completed").length}/
                {trace.length} nodes complete
              </b>
              <small>Run {r.id.slice(0, 8)}</small>
            </div>
          </div>
          <div className="chain">
            {trace.map((n, i) => (
              <div key={n.name}>
                <small>
                  {pad(i + 1)} <Check />
                </small>
                <h3>{n.name}</h3>
                <p>{n.result}</p>
                <small>{n.ms} ms</small>
              </div>
            ))}
          </div>
          <div className="sources">
            <span>
              Storage<b>{flow?.storage}</b>
            </span>
            <span>
              Speech<b>{summary.audio_clarity}</b>
            </span>
            <span>
              Vision<b>{summary.visual_clarity}</b>
            </span>
          </div>
          {r.warnings.map((w, i) => (
            <p className="quiet" key={i}>
              {w}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
