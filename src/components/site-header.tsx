import Link from "next/link";

export function SiteHeader({ solid = false }: { solid?: boolean }) {
  if (solid) {
    return (
      <header className="relative z-20 flex items-center justify-between border-b border-[var(--line)] bg-[var(--cream)]/80 px-5 py-5 backdrop-blur-md sm:px-8 lg:px-12">
        <Link href="/" className="group flex items-baseline gap-1.5">
          <span className="font-[family-name:var(--font-display)] text-2xl tracking-tight text-[var(--pine)] transition-colors group-hover:text-[var(--leaf)]">
            VitaMatch
          </span>
          <span className="hidden text-[11px] font-medium uppercase tracking-[0.18em] text-[var(--quiet)] sm:inline">
            Daily blend
          </span>
        </Link>
        <nav className="flex items-center gap-3 sm:gap-5">
          <Link
            href="/customize"
            className="rounded-xl bg-[var(--pine)] px-4 py-2 text-sm font-semibold text-[var(--foam)] transition-transform hover:-translate-y-0.5"
          >
            Start
          </Link>
        </nav>
      </header>
    );
  }

  return (
    <header className="relative z-20 flex items-center justify-between px-5 py-5 sm:px-8 lg:px-12">
      <Link href="/" className="group flex items-baseline gap-1.5">
        <span className="font-[family-name:var(--font-display)] text-2xl tracking-tight text-white">
          VitaMatch
        </span>
        <span className="hidden text-[11px] font-medium uppercase tracking-[0.18em] text-white/55 sm:inline">
          Daily blend
        </span>
      </Link>
      <nav className="flex items-center gap-3 sm:gap-5">
        <Link
          href="/customize"
          className="text-sm font-medium text-white/80 transition-colors hover:text-white"
        >
          Build yours
        </Link>
        <Link
          href="/customize"
          className="rounded-xl bg-white/15 px-4 py-2 text-sm font-semibold text-white backdrop-blur-sm transition-colors hover:bg-white/25"
        >
          Start
        </Link>
      </nav>
    </header>
  );
}
