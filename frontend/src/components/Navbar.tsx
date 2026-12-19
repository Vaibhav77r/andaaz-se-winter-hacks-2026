import { useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Menu, Sparkles, UserCheck, X } from 'lucide-react';
import { useAppContext } from '../context/AppContext';

export function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { health, setSignInModalOpen } = useAppContext();
  const location = useLocation();
  const navigate = useNavigate();

  const isLive = health?.mode === 'live';

  const handleHowItWorksClick = (e: React.MouseEvent) => {
    e.preventDefault();
    setMobileOpen(false);
    if (location.pathname !== '/') {
      navigate('/#how-it-works');
      setTimeout(() => {
        document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth' });
      }, 150);
    } else {
      document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `text-sm font-medium transition-colors ${
      isActive ? 'text-[#A65D3F]' : 'text-[#29231F]/80 hover:text-[#A65D3F]'
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-[#D9B99B]/45 bg-[#FAF7F0]/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
        <Link to="/" className="flex items-center gap-3 group">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#A65D3F] text-white shadow-sm transition-transform group-hover:scale-105">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              className="h-5 w-5"
              stroke="currentColor"
              strokeWidth="1.8"
            >
              <path d="M5 13c0 4.2 3.1 7 7 7s7-2.8 7-7H5Z" />
              <path d="M3 13h18" strokeLinecap="round" />
              <path d="M9.5 9c0-1.5 1-2.2 1-3.5M14.5 9c0-1.5 1-2.2 1-3.5" strokeLinecap="round" />
            </svg>
          </div>
          <div>
            <span className="font-editorial block text-2xl font-bold leading-none tracking-tight text-[#29231F]">
              Andaaz Se
            </span>
            <span className="block text-[10px] font-medium uppercase tracking-[0.18em] text-[#81766D]">
              Heirloom Cookbook AI
            </span>
          </div>
        </Link>

        <nav className="hidden items-center gap-7 lg:flex">
          <NavLink to="/" end className={navLinkClass}>
            Home
          </NavLink>
          <NavLink to="/explore" className={navLinkClass}>
            Explore Recipes
          </NavLink>
          <a
            href="/#how-it-works"
            onClick={handleHowItWorksClick}
            className="text-sm font-medium text-[#29231F]/80 transition-colors hover:text-[#A65D3F]"
          >
            How It Works
          </a>
          <NavLink to="/about" className={navLinkClass}>
            About
          </NavLink>
          <NavLink to="/dashboard" className={navLinkClass}>
            Dashboard
          </NavLink>
        </nav>

        <div className="hidden items-center gap-3 lg:flex">
          <span
            title={
              isLive
                ? 'Live AWS Mode: S3, Transcribe, Bedrock & Strands Agents'
                : 'Demo Mode: Sample transcripts and clearly labeled simulated AI responses'
            }
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold tracking-wide ${
              isLive
                ? 'border-emerald-700/25 bg-emerald-50 text-emerald-900'
                : 'border-[#D9B99B] bg-[#F3ECE1] text-[#7B432B]'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                isLive ? 'bg-emerald-600' : 'bg-[#A65D3F]'
              }`}
            />
            {isLive ? 'LIVE AWS MODE' : 'DEMO MODE'}
          </span>

          <button
            type="button"
            onClick={() => setSignInModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9B99B] bg-white px-3.5 py-2 text-sm font-medium text-[#29231F] transition hover:bg-[#F3ECE1]"
          >
            <UserCheck className="h-4 w-4 text-[#A65D3F]" />
            Sign In
          </button>

          <Link
            to="/studio"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#A65D3F] px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-[#8C4A30]"
          >
            <Sparkles className="h-4 w-4" />
            Record a recipe
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label="Toggle navigation menu"
          className="rounded-xl border border-[#D9B99B] bg-white p-2 text-[#29231F] lg:hidden"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileOpen && (
        <div className="border-t border-[#D9B99B]/45 bg-[#FAF7F0] px-4 pb-5 pt-3 lg:hidden">
          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between rounded-2xl bg-[#F3ECE1] px-3.5 py-2">
              <span className="text-xs font-semibold text-[#7B432B]">
                {isLive ? 'LIVE AWS MODE' : 'DEMO MODE'}
              </span>
              <span className="text-[11px] text-[#81766D]">
                {isLive ? 'Real AWS Pipeline' : 'Local Demo Fixtures'}
              </span>
            </div>
            <Link
              to="/"
              onClick={() => setMobileOpen(false)}
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#29231F] hover:bg-[#F3ECE1]"
            >
              Home
            </Link>
            <Link
              to="/explore"
              onClick={() => setMobileOpen(false)}
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#29231F] hover:bg-[#F3ECE1]"
            >
              Explore Recipes
            </Link>
            <a
              href="/#how-it-works"
              onClick={handleHowItWorksClick}
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#29231F] hover:bg-[#F3ECE1]"
            >
              How It Works
            </a>
            <Link
              to="/about"
              onClick={() => setMobileOpen(false)}
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#29231F] hover:bg-[#F3ECE1]"
            >
              About
            </Link>
            <Link
              to="/dashboard"
              onClick={() => setMobileOpen(false)}
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#29231F] hover:bg-[#F3ECE1]"
            >
              Dashboard
            </Link>
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  setSignInModalOpen(true);
                }}
                className="flex-1 rounded-xl border border-[#D9B99B] bg-white px-4 py-2.5 text-sm font-medium text-[#29231F]"
              >
                Sign In
              </button>
              <Link
                to="/studio"
                onClick={() => setMobileOpen(false)}
                className="flex-1 rounded-xl bg-[#A65D3F] px-4 py-2.5 text-center text-sm font-semibold text-white"
              >
                Record a recipe
              </Link>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
