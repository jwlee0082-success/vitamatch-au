import Link from "next/link";
import { ArrowRight, Droplets, FlaskConical, SlidersHorizontal } from "lucide-react";
import { SiteHeader } from "@/components/site-header";

export default function HomePage() {
  return (
    <div className="flex min-h-full flex-col">
      <div className="relative flex min-h-dvh flex-col overflow-hidden">
        <div
          aria-hidden
          className="hero-shimmer absolute inset-0 bg-[linear-gradient(135deg,#143229_0%,#1b3a2f_28%,#2f6b52_55%,#7a9e4a_78%,#d6e86a_100%)]"
        />
        <div
          aria-hidden
          className="absolute inset-0 leaf-pattern opacity-50 mix-blend-soft-light"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -right-20 top-24 h-[26rem] w-[26rem] rounded-full bg-[radial-gradient(circle_at_center,#d6e86a66,transparent_68%)] blur-2xl animate-drift"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -left-24 bottom-10 h-80 w-80 rounded-full bg-[radial-gradient(circle_at_center,#ffffff33,transparent_70%)] blur-2xl"
        />

        <SiteHeader />

        <section className="relative z-10 flex flex-1 flex-col justify-end px-5 pb-16 pt-10 sm:px-8 sm:pb-20 lg:px-12 lg:pb-24">
          <div className="mx-auto w-full max-w-6xl animate-rise">
            <p className="font-[family-name:var(--font-display)] text-6xl leading-[0.92] tracking-tight text-white sm:text-7xl lg:text-8xl">
              VitaMatch
            </p>
            <h1 className="mt-5 max-w-xl text-xl font-medium leading-snug text-white/90 sm:text-2xl">
              Customize your own nutrition supplements.
            </h1>
            <p className="mt-3 max-w-md text-base text-white/70">
              A daily blend matched to your goals, diet, and lifestyle — every
              dose yours to tune.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/customize"
                className="inline-flex items-center gap-2 rounded-xl bg-[var(--citrus)] px-6 py-3.5 text-sm font-semibold text-[var(--pine)] shadow-[0_20px_40px_-24px_rgba(0,0,0,0.45)] transition-transform hover:-translate-y-0.5"
              >
                Build my blend
                <ArrowRight className="size-4" />
              </Link>
              <a
                href="#how"
                className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-5 py-3.5 text-sm font-medium text-white backdrop-blur-sm transition-colors hover:bg-white/20"
              >
                See how it works
              </a>
            </div>
          </div>
        </section>
      </div>

      <main className="flex-1">
        <section
          id="how"
          className="border-t border-[var(--line)] px-5 py-20 sm:px-8 lg:px-12"
        >
          <div className="mx-auto max-w-6xl">
            <h2 className="font-[family-name:var(--font-display)] text-3xl text-[var(--pine)] sm:text-4xl">
              Three steps to your pack
            </h2>
            <p className="mt-3 max-w-xl text-[var(--quiet)]">
              Answer a few questions, refine the formula, and walk away with a
              named daily blend.
            </p>
            <ol className="mt-12 grid gap-10 md:grid-cols-3">
              {[
                {
                  icon: FlaskConical,
                  title: "Set your goals",
                  body: "Energy, sleep, immunity, focus, fitness, or skin — pick up to three.",
                },
                {
                  icon: SlidersHorizontal,
                  title: "Tune every dose",
                  body: "We draft a stack from your lifestyle. You slide doses and swap actives.",
                },
                {
                  icon: Droplets,
                  title: "Name your pack",
                  body: "Review the monthly blend, save the formula, and start fresh anytime.",
                },
              ].map((item, i) => (
                <li key={item.title}>
                  <span className="mb-4 flex size-11 items-center justify-center rounded-2xl bg-[var(--pine)] text-[var(--citrus)]">
                    <item.icon className="size-5" />
                  </span>
                  <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--leaf)]">
                    0{i + 1}
                  </p>
                  <h3 className="mt-2 font-[family-name:var(--font-display)] text-2xl text-[var(--pine)]">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-[var(--quiet)]">{item.body}</p>
                </li>
              ))}
            </ol>
            <Link
              href="/customize"
              className="mt-12 inline-flex items-center gap-2 rounded-xl bg-[var(--pine)] px-6 py-3.5 text-sm font-semibold text-[var(--foam)] transition-transform hover:-translate-y-0.5"
            >
              Start customizing
              <ArrowRight className="size-4" />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-[var(--line)] px-5 py-8 text-sm text-[var(--quiet)] sm:px-8 lg:px-12">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="font-[family-name:var(--font-display)] text-lg text-[var(--pine)]">
            VitaMatch
          </p>
          <p>
            Educational demo only — not medical advice. Talk with a clinician
            before starting supplements.
          </p>
        </div>
      </footer>
    </div>
  );
}
