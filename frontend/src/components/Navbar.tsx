import { supabase } from "../lib/supabase";

interface NavbarProps {
  email?: string;
}

export default function Navbar({ email }: NavbarProps) {
  return (
    <header className="border-b border-gray-200 bg-white shadow-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600">
            <svg className="h-5 w-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </div>
          <span className="text-lg font-bold text-gray-900">DocAnon</span>
        </div>

        <div className="flex items-center gap-4">
          {email && <span className="hidden text-sm text-gray-500 sm:block">{email}</span>}
          <button
            onClick={() => supabase.auth.signOut()}
            className="btn-secondary py-1.5 text-xs"
          >
            Sign out
          </button>
        </div>
      </div>
    </header>
  );
}
