"use client";

import { useMemo, useState, useTransition } from "react";
import Link from "next/link";
import { Check, ChevronLeft, ChevronRight, Leaf, Plus, Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Slider } from "@/components/ui/slider";
import { cn } from "@/lib/utils";
import {
  GOALS,
  INGREDIENTS,
  type ActivityId,
  type BlendItem,
  type DietId,
  type GoalId,
  type StressId,
  blendPrice,
  formatDose,
  getIngredient,
  recommendBlend,
} from "@/lib/supplements";

const STEPS = ["Goals", "Lifestyle", "Blend", "Pack"] as const;

const DIETS: { id: DietId; label: string; hint: string }[] = [
  { id: "omnivore", label: "Omnivore", hint: "No ingredient limits" },
  { id: "pescatarian", label: "Pescatarian", hint: "Fish oils welcome" },
  { id: "vegetarian", label: "Vegetarian", hint: "No collagen" },
  { id: "vegan", label: "Vegan", hint: "Plant-only stack" },
];

const ACTIVITIES: { id: ActivityId; label: string; hint: string }[] = [
  { id: "low", label: "Mostly desk", hint: "Light movement" },
  { id: "moderate", label: "Active week", hint: "Walks & workouts" },
  { id: "high", label: "Training hard", hint: "5+ sessions" },
];

const STRESS: { id: StressId; label: string; hint: string }[] = [
  { id: "calm", label: "Mostly calm", hint: "Steady days" },
  { id: "busy", label: "Busy seasons", hint: "Peaks and valleys" },
  { id: "high", label: "Always on", hint: "Need resilience" },
];

export function CustomizeWizard() {
  const [step, setStep] = useState(0);
  const [goals, setGoals] = useState<GoalId[]>([]);
  const [diet, setDiet] = useState<DietId>("omnivore");
  const [activity, setActivity] = useState<ActivityId>("moderate");
  const [stress, setStress] = useState<StressId>("busy");
  const [blend, setBlend] = useState<BlendItem[]>([]);
  const [blendReady, setBlendReady] = useState(false);
  const [packName, setPackName] = useState("My Daily Blend");
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();

  const progress = ((step + 1) / STEPS.length) * 100;
  const price = useMemo(() => blendPrice(blend), [blend]);

  function toggleGoal(id: GoalId) {
    setGoals((prev) => {
      if (prev.includes(id)) return prev.filter((g) => g !== id);
      if (prev.length >= 3) return prev;
      return [...prev, id];
    });
    setBlendReady(false);
  }

  function buildRecommendation() {
    startTransition(() => {
      const next = recommendBlend(goals, diet, activity, stress);
      setBlend(next);
      setBlendReady(true);
      setStep(2);
    });
  }

  function updateDose(ingredientId: string, dose: number) {
    setBlend((prev) =>
      prev.map((item) =>
        item.ingredientId === ingredientId ? { ...item, dose } : item
      )
    );
  }

  function removeItem(ingredientId: string) {
    setBlend((prev) => prev.filter((i) => i.ingredientId !== ingredientId));
  }

  function addIngredient(ingredientId: string) {
    const ing = getIngredient(ingredientId);
    if (!ing || blend.some((b) => b.ingredientId === ingredientId)) return;
    if (blend.length >= 6) return;
    setBlend((prev) => [...prev, { ingredientId, dose: ing.defaultDose }]);
  }

  const availableToAdd = INGREDIENTS.filter(
    (ing) =>
      !blend.some((b) => b.ingredientId === ing.id) &&
      !(diet === "vegan" && !ing.vegan) &&
      !(diet === "vegetarian" && ing.id === "collagen")
  );

  function canContinue(): boolean {
    if (step === 0) return goals.length >= 1;
    if (step === 1) return true;
    if (step === 2) return blend.length >= 1;
    return true;
  }

  function next() {
    if (step === 1) {
      buildRecommendation();
      return;
    }
    if (step < STEPS.length - 1) setStep((s) => s + 1);
  }

  function back() {
    if (step > 0) setStep((s) => s - 1);
  }

  return (
    <div className="mx-auto w-full max-w-3xl px-5 pb-24 pt-6 sm:px-8">
      <div className="mb-8">
        <div className="mb-3 flex items-center justify-between gap-4">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--leaf)]">
            Step {step + 1} · {STEPS[step]}
          </p>
          <p className="text-xs text-[var(--quiet)]">
            {goals.length}/3 goals · up to 6 actives
          </p>
        </div>
        <Progress value={progress} className="h-1.5 bg-[var(--mist)]" />
        <div className="mt-3 flex gap-2">
          {STEPS.map((label, i) => (
            <span
              key={label}
              className={cn(
                "text-[11px] font-medium tracking-wide",
                i === step
                  ? "text-[var(--pine)]"
                  : i < step
                    ? "text-[var(--leaf)]"
                    : "text-[var(--quiet)]"
              )}
            >
              {label}
              {i < STEPS.length - 1 ? " ·" : ""}
            </span>
          ))}
        </div>
      </div>

      {step === 0 && (
        <section className="animate-rise">
          <h1 className="font-[family-name:var(--font-display)] text-3xl leading-tight text-[var(--pine)] sm:text-4xl">
            What should your blend support?
          </h1>
          <p className="mt-3 max-w-xl text-[var(--ink-soft)]">
            Pick up to three priorities. We&apos;ll draft a formula, then you
            fine-tune every dose.
          </p>
          <div className="mt-8 grid gap-3 sm:grid-cols-2">
            {GOALS.map((goal) => {
              const selected = goals.includes(goal.id);
              return (
                <button
                  key={goal.id}
                  type="button"
                  onClick={() => toggleGoal(goal.id)}
                  className={cn(
                    "group relative flex flex-col items-start rounded-2xl border px-5 py-4 text-left transition-all duration-300",
                    selected
                      ? "border-[var(--pine)] bg-[var(--pine)] text-[var(--foam)] shadow-[0_18px_40px_-28px_rgba(27,58,47,0.7)]"
                      : "border-[var(--line)] bg-white/70 hover:-translate-y-0.5 hover:border-[var(--leaf)] hover:bg-white"
                  )}
                >
                  <span
                    className={cn(
                      "mb-3 h-1.5 w-10 rounded-full transition-colors",
                      selected ? "bg-[var(--citrus)]" : "bg-[var(--mist)]"
                    )}
                    style={!selected ? { background: goal.accent } : undefined}
                  />
                  <span className="font-[family-name:var(--font-display)] text-xl">
                    {goal.label}
                  </span>
                  <span
                    className={cn(
                      "mt-1 text-sm",
                      selected ? "text-[var(--foam)]/80" : "text-[var(--quiet)]"
                    )}
                  >
                    {goal.blurb}
                  </span>
                  {selected && (
                    <Check className="absolute right-4 top-4 size-4 text-[var(--citrus)]" />
                  )}
                </button>
              );
            })}
          </div>
        </section>
      )}

      {step === 1 && (
        <section className="animate-rise space-y-10">
          <div>
            <h1 className="font-[family-name:var(--font-display)] text-3xl leading-tight text-[var(--pine)] sm:text-4xl">
              How do you live day to day?
            </h1>
            <p className="mt-3 max-w-xl text-[var(--ink-soft)]">
              Diet, movement, and stress shape which actives we surface first.
            </p>
          </div>

          <ChoiceGroup
            title="Eating style"
            options={DIETS}
            value={diet}
            onChange={(v) => {
              setDiet(v);
              setBlendReady(false);
            }}
          />
          <ChoiceGroup
            title="Activity level"
            options={ACTIVITIES}
            value={activity}
            onChange={(v) => {
              setActivity(v);
              setBlendReady(false);
            }}
          />
          <ChoiceGroup
            title="Stress load"
            options={STRESS}
            value={stress}
            onChange={(v) => {
              setStress(v);
              setBlendReady(false);
            }}
          />
        </section>
      )}

      {step === 2 && (
        <section className="animate-rise">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-[family-name:var(--font-display)] text-3xl leading-tight text-[var(--pine)] sm:text-4xl">
                Tune your formula
              </h1>
              <p className="mt-3 max-w-xl text-[var(--ink-soft)]">
                {blendReady
                  ? "Recommended from your answers — adjust doses or swap actives."
                  : "Add actives and set daily doses for your pack."}
              </p>
            </div>
            <div className="rounded-xl bg-[var(--pine)] px-4 py-3 text-[var(--foam)]">
              <p className="text-[10px] uppercase tracking-[0.16em] text-[var(--foam)]/70">
                Monthly
              </p>
              <p className="font-[family-name:var(--font-display)] text-2xl">
                ${price.toFixed(2)}
              </p>
            </div>
          </div>

          {pending && (
            <p className="mt-6 flex items-center gap-2 text-sm text-[var(--leaf)]">
              <Sparkles className="size-4 animate-pulse" />
              Matching ingredients…
            </p>
          )}

          <ul className="mt-8 space-y-4">
            {blend.map((item) => {
              const ing = getIngredient(item.ingredientId);
              if (!ing) return null;
              return (
                <li
                  key={item.ingredientId}
                  className="rounded-2xl border border-[var(--line)] bg-white/80 p-4 sm:p-5"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-[family-name:var(--font-display)] text-xl text-[var(--pine)]">
                          {ing.name}
                        </h3>
                        <span className="rounded-md bg-[var(--mist)] px-2 py-0.5 text-[11px] font-medium text-[var(--leaf)]">
                          {ing.category}
                        </span>
                        {!ing.vegan && (
                          <span className="rounded-md bg-[var(--sand)] px-2 py-0.5 text-[11px] font-medium text-[var(--pine)]">
                            Not vegan
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-sm text-[var(--quiet)]">
                        {ing.benefit}
                      </p>
                    </div>
                    <button
                      type="button"
                      aria-label={`Remove ${ing.name}`}
                      onClick={() => removeItem(item.ingredientId)}
                      className="rounded-lg p-1.5 text-[var(--quiet)] transition-colors hover:bg-[var(--mist)] hover:text-[var(--pine)]"
                    >
                      <X className="size-4" />
                    </button>
                  </div>
                  <div className="mt-5">
                    <div className="mb-2 flex justify-between text-sm">
                      <span className="text-[var(--ink-soft)]">Daily dose</span>
                      <span className="font-semibold text-[var(--pine)]">
                        {formatDose(item.dose, ing.unit)}
                      </span>
                    </div>
                    <Slider
                      min={ing.minDose}
                      max={ing.maxDose}
                      step={ing.step}
                      value={[item.dose]}
                      onValueChange={(v) => {
                        const next = Array.isArray(v) ? v[0] : v;
                        if (typeof next === "number") {
                          updateDose(item.ingredientId, next);
                        }
                      }}
                    />
                    <div className="mt-1 flex justify-between text-[11px] text-[var(--quiet)]">
                      <span>{formatDose(ing.minDose, ing.unit)}</span>
                      <span>{formatDose(ing.maxDose, ing.unit)}</span>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>

          {blend.length === 0 && (
            <p className="mt-8 rounded-2xl border border-dashed border-[var(--line)] bg-white/50 px-5 py-8 text-center text-[var(--quiet)]">
              No actives yet. Add from the catalog below or go back to rebuild a
              recommendation.
            </p>
          )}

          {availableToAdd.length > 0 && blend.length < 6 && (
            <div className="mt-10">
              <h2 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-[0.14em] text-[var(--leaf)]">
                <Plus className="size-4" />
                Add an active
              </h2>
              <div className="mt-4 flex flex-wrap gap-2">
                {availableToAdd.map((ing) => (
                  <button
                    key={ing.id}
                    type="button"
                    onClick={() => addIngredient(ing.id)}
                    className="rounded-xl border border-[var(--line)] bg-white/70 px-3 py-2 text-sm text-[var(--pine)] transition-all hover:border-[var(--leaf)] hover:bg-white"
                  >
                    {ing.name}
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {step === 3 && (
        <section className="animate-rise">
          <h1 className="font-[family-name:var(--font-display)] text-3xl leading-tight text-[var(--pine)] sm:text-4xl">
            Your pack is ready
          </h1>
          <p className="mt-3 max-w-xl text-[var(--ink-soft)]">
            Name it, review the stack, and save this sample formula. Checkout is
            mocked for this demo — no payment required.
          </p>

          <label htmlFor="pack-name" className="mt-8 block">
            <span className="text-xs font-semibold uppercase tracking-[0.16em] text-[var(--leaf)]">
              Pack name
            </span>
            <input
              id="pack-name"
              name="packName"
              type="text"
              autoComplete="off"
              value={packName}
              onChange={(e) => setPackName(e.target.value)}
              className="mt-2 w-full rounded-xl border border-[var(--line)] bg-white/90 px-4 py-3 text-lg text-[var(--pine)] outline-none ring-[var(--leaf)]/30 transition focus:ring-4"
              maxLength={40}
            />
          </label>

          <div className="mt-8 overflow-hidden rounded-3xl border border-[var(--line)] bg-[linear-gradient(160deg,#f4faf6_0%,#ffffff_45%,#eef6f1_100%)]">
            <div className="border-b border-[var(--line)] px-6 py-5 sm:px-8">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="flex size-11 items-center justify-center rounded-2xl bg-[var(--pine)] text-[var(--citrus)]">
                    <Leaf className="size-5" />
                  </span>
                  <div>
                    <p className="font-[family-name:var(--font-display)] text-2xl text-[var(--pine)]">
                      {packName || "Untitled blend"}
                    </p>
                    <p className="text-sm text-[var(--quiet)]">
                      {blend.length} actives · 30-day supply
                    </p>
                  </div>
                </div>
                <p className="font-[family-name:var(--font-display)] text-3xl text-[var(--pine)]">
                  ${price.toFixed(2)}
                  <span className="ml-1 text-sm font-sans font-medium text-[var(--quiet)]">
                    /mo
                  </span>
                </p>
              </div>
            </div>
            <ul className="divide-y divide-[var(--line)] px-6 sm:px-8">
              {blend.map((item) => {
                const ing = getIngredient(item.ingredientId);
                if (!ing) return null;
                return (
                  <li
                    key={item.ingredientId}
                    className="flex items-center justify-between gap-4 py-4"
                  >
                    <div>
                      <p className="font-medium text-[var(--pine)]">{ing.name}</p>
                      <p className="text-sm text-[var(--quiet)]">{ing.benefit}</p>
                    </div>
                    <p className="shrink-0 text-sm font-semibold text-[var(--leaf)]">
                      {formatDose(item.dose, ing.unit)}
                    </p>
                  </li>
                );
              })}
            </ul>
            <div className="flex flex-wrap gap-2 border-t border-[var(--line)] px-6 py-4 sm:px-8">
              {goals.map((id) => {
                const g = GOALS.find((x) => x.id === id);
                return (
                  <span
                    key={id}
                    className="rounded-md bg-[var(--mist)] px-2.5 py-1 text-xs font-medium text-[var(--pine)]"
                  >
                    {g?.label}
                  </span>
                );
              })}
              <span className="rounded-md bg-[var(--sand)] px-2.5 py-1 text-xs font-medium text-[var(--pine)]">
                {DIETS.find((d) => d.id === diet)?.label}
              </span>
            </div>
          </div>

          {saved ? (
            <div className="mt-8 rounded-2xl border border-[var(--leaf)]/40 bg-[var(--mist)] px-5 py-6 text-center">
              <p className="font-[family-name:var(--font-display)] text-2xl text-[var(--pine)]">
                Formula saved locally
              </p>
              <p className="mt-2 text-sm text-[var(--ink-soft)]">
                This demo stores nothing on a server. Reopen Build yours anytime
                to craft another pack.
              </p>
              <Link
                href="/"
                className="mt-5 inline-flex rounded-xl bg-[var(--pine)] px-5 py-2.5 text-sm font-semibold text-[var(--foam)]"
              >
                Back to home
              </Link>
            </div>
          ) : (
            <Button
              size="lg"
              className="mt-8 h-12 w-full rounded-xl bg-[var(--citrus)] text-base font-semibold text-[var(--pine)] hover:bg-[var(--citrus)]/90 sm:w-auto sm:px-8"
              onClick={() => setSaved(true)}
            >
              Save my blend
            </Button>
          )}
        </section>
      )}

      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-[var(--line)] bg-[var(--cream)]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-5 py-3 sm:px-8">
          <Button
            variant="ghost"
            onClick={back}
            disabled={step === 0}
            className="gap-1 text-[var(--pine)]"
          >
            <ChevronLeft className="size-4" />
            Back
          </Button>
          {step < STEPS.length - 1 ? (
            <Button
              onClick={next}
              disabled={!canContinue() || pending}
              className="gap-1 rounded-xl bg-[var(--pine)] px-5 text-[var(--foam)] hover:bg-[var(--pine)]/90"
            >
              {step === 1 ? "Build blend" : "Continue"}
              <ChevronRight className="size-4" />
            </Button>
          ) : (
            <span className="text-xs text-[var(--quiet)]">Final review</span>
          )}
        </div>
      </div>
    </div>
  );
}

function ChoiceGroup<T extends string>({
  title,
  options,
  value,
  onChange,
}: {
  title: string;
  options: { id: T; label: string; hint: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div>
      <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--leaf)]">
        {title}
      </h2>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {options.map((opt) => {
          const selected = value === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => onChange(opt.id)}
              className={cn(
                "rounded-xl border px-4 py-3 text-left transition-all",
                selected
                  ? "border-[var(--pine)] bg-[var(--pine)] text-[var(--foam)]"
                  : "border-[var(--line)] bg-white/70 hover:border-[var(--leaf)]"
              )}
            >
              <span className="block font-medium">{opt.label}</span>
              <span
                className={cn(
                  "mt-0.5 block text-sm",
                  selected ? "text-[var(--foam)]/75" : "text-[var(--quiet)]"
                )}
              >
                {opt.hint}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
