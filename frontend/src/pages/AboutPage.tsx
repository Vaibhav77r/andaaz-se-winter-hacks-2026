import { Link } from 'react-router-dom';
import {
  Cloud,
  Cpu,
  Database,
  FileAudio,
  FileText,
  Globe2,
  HeartHandshake,
  ShieldCheck,
  Sparkles,
  Upload,
} from 'lucide-react';

export function AboutPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
          About &amp; Cultural Impact
        </span>
        <h1 className="font-editorial mt-2 text-4xl font-bold text-[#29231F] sm:text-5xl">
          Why &ldquo;Andaaz Se&rdquo; Matters
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#5F544D]">
          Across Indian households, generations of culinary wisdom live in spoken stories, sensory
          instincts, and regional idioms—&ldquo;cook until the ghee separates,&rdquo; &ldquo;add milk
          when the carrots soften,&rdquo; &ldquo;just enough jaggery by eye.&rdquo; Once elders stop
          cooking, those unwritten instructions vanish. Andaaz Se preserves both the{' '}
          <em>ingredients</em> and the <em>soul of how they are cooked</em>.
        </p>
      </div>

      {/* 4 Impact Pillars */}
      <div className="mt-10 grid gap-6 md:grid-cols-2">
        {[
          {
            icon: HeartHandshake,
            title: 'Traditional Knowledge Preservation',
            body: 'Captures unspoken visual cues, pot choices, flame pacing, and generational family tips that standard recipe blogs routinely strip away.',
          },
          {
            icon: Globe2,
            title: 'Multilingual Accessibility',
            body: 'Respects native cooking voices in Hindi, Marathi, and English—preserving the original transcript word-for-word while offering optional English translation.',
          },
          {
            icon: ShieldCheck,
            title: 'Honest AI Documentation',
            body: 'Never hallucinates exact gram weights or cooking times when elders cook by instinct. Every detail carries explicit provenance and uncertainty flags.',
          },
          {
            icon: Sparkles,
            title: 'Intergenerational Connection',
            body: 'Transforms kitchen phone recordings into searchable, editable, printable heirloom recipe cards that grandchildren can actually cook from.',
          },
        ].map((pillar) => (
          <div key={pillar.title} className="editorial-card rounded-3xl p-6">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F3ECE1] text-[#A65D3F]">
              <pillar.icon className="h-5 w-5" />
            </div>
            <h2 className="font-editorial mt-4 text-2xl font-bold text-[#29231F]">
              {pillar.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#5F544D]">{pillar.body}</p>
          </div>
        ))}
      </div>

      {/* AWS Architecture Diagram Section */}
      <div className="parchment-panel mt-12 rounded-[2rem] p-6 sm:p-10">
        <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#A65D3F]">
          AWS Winter Hacks Architecture
        </span>
        <h2 className="font-editorial mt-2 text-3xl font-bold text-[#29231F]">
          End-to-End Cloud &amp; Agentic Workflow
        </h2>
        <p className="mt-2 max-w-2xl text-sm text-[#5F544D]">
          Designed around clean provider abstractions: run locally in DEMO MODE with transparent
          sample fixtures, or switch <code className="font-mono">APP_MODE=live</code> for real AWS
          media storage, speech transcription, and Strands + Bedrock reasoning.
        </p>

        <div className="mt-8 grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl border border-[#D9B99B] bg-white p-4">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#A65D3F]">
              <Cloud className="h-4 w-4" />
              1. Private Storage &amp; Media
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#5F544D]">
              <strong>Amazon S3</strong> keeps uploaded videos, audio, and extracted artifacts
              private with AES-256 encryption. <strong>FFmpeg</strong> extracts 16kHz audio and
              representative frame samples at adaptive intervals.
            </p>
          </div>

          <div className="rounded-2xl border border-[#D9B99B] bg-white p-4">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#A65D3F]">
              <FileAudio className="h-4 w-4" />
              2. Speech &amp; Visual AI
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#5F544D]">
              <strong>Amazon Transcribe</strong> converts Hindi (<code className="font-mono">hi-IN</code>),
              Marathi (<code className="font-mono">mr-IN</code>), and English (<code className="font-mono">en-IN</code>)
              speech asynchronously while <strong>Amazon Bedrock</strong> vision analyzes sampled frames.
            </p>
          </div>

          <div className="rounded-2xl border border-[#D9B99B] bg-white p-4">
            <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#A65D3F]">
              <Cpu className="h-4 w-4" />
              3. Strands Agents &amp; Export
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#5F544D]">
              A 7-tool <strong>Strands Recipe Agent</strong> synthesizes strictly validated
              Pydantic JSON into the database, powering interactive review, search, and{' '}
              <strong>ReportLab PDF</strong> export.
            </p>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#D9B99B] bg-white/80 p-4 text-xs text-[#5F544D]">
          <div className="flex items-center gap-3">
            <Database className="h-4 w-4 text-[#A65D3F]" />
            <span>
              Optional serverless scaling via <strong>AWS Lambda</strong> S3-event triggers is
              documented in <code className="font-mono">docs/system_architecture.md</code>.
            </span>
          </div>
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[#A65D3F]" />
            <span>Strict IAM least-privilege &amp; zero frontend credentials</span>
          </div>
        </div>
      </div>

      <div className="mt-10 flex flex-wrap justify-center gap-4">
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-2xl bg-[#A65D3F] px-6 py-3 text-sm font-semibold text-white hover:bg-[#8C4A30]"
        >
          <Upload className="h-4 w-4" />
          Preserve Your First Recipe
        </Link>
        <Link
          to="/explore"
          className="rounded-2xl border border-[#D9B99B] bg-white px-6 py-3 text-sm font-semibold text-[#29231F] hover:bg-[#F3ECE1]"
        >
          Explore Demo Cookbook
        </Link>
      </div>
    </div>
  );
}
