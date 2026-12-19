import { Link } from 'react-router-dom';
import { useAppContext } from '../context/AppContext';

export function Footer() {
  const { health } = useAppContext();

  return (
    <footer className="border-t border-[#D9B99B]/55 bg-[#F4EDE2] text-[#29231F]">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-4 lg:px-8">
        <div className="md:col-span-2">
          <h3 className="font-editorial text-3xl font-bold text-[#29231F]">Andaaz Se</h3>
          <p className="mt-1 text-xs font-semibold uppercase tracking-[0.2em] text-[#A65D3F]">
            Preserving Generations, One Recipe at a Time
          </p>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-[#81766D]">
            Transforming family cooking stories in Hindi, Marathi, and English into structured,
            verifiable digital cookbooks without inventing missing measurements.
          </p>
          <p className="mt-4 text-xs text-[#81766D]">
            Active Runtime:{' '}
            <span className="font-semibold text-[#29231F]">
              {health?.mode === 'live' ? 'LIVE AWS MODE' : 'DEMO MODE'}
            </span>{' '}
            · AWS Winter Hacks Solo Developer MVP
          </p>
        </div>

        <div>
          <h4 className="text-xs font-bold uppercase tracking-widest text-[#81766D]">
            Explore Platform
          </h4>
          <ul className="mt-4 space-y-2.5 text-sm">
            <li>
              <Link to="/" className="hover:text-[#A65D3F]">
                Home
              </Link>
            </li>
            <li>
              <Link to="/upload" className="hover:text-[#A65D3F]">
                Preserve a Recipe
              </Link>
            </li>
            <li>
              <Link to="/explore" className="hover:text-[#A65D3F]">
                Explore Cookbook
              </Link>
            </li>
            <li>
              <Link to="/dashboard" className="hover:text-[#A65D3F]">
                Family Dashboard
              </Link>
            </li>
          </ul>
        </div>

        <div>
          <h4 className="text-xs font-bold uppercase tracking-widest text-[#81766D]">
            Architecture & Trust
          </h4>
          <ul className="mt-4 space-y-2.5 text-sm">
            <li>
              <Link to="/about" className="hover:text-[#A65D3F]">
                Cultural Impact & Story
              </Link>
            </li>
            <li>
              <span className="text-[#81766D]">Amazon S3 · Transcribe</span>
            </li>
            <li>
              <span className="text-[#81766D]">Amazon Bedrock · Strands Agents</span>
            </li>
            <li>
              <span className="text-[#81766D]">FFmpeg Media Pipeline</span>
            </li>
          </ul>
        </div>
      </div>
    </footer>
  );
}
