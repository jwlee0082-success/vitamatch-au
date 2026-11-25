export type GoalId =
  | "energy"
  | "sleep"
  | "immunity"
  | "focus"
  | "fitness"
  | "skin";

export type DietId =
  | "omnivore"
  | "vegetarian"
  | "vegan"
  | "pescatarian";

export type ActivityId = "low" | "moderate" | "high";

export type StressId = "calm" | "busy" | "high";

export interface Goal {
  id: GoalId;
  label: string;
  blurb: string;
  accent: string;
}

export interface Ingredient {
  id: string;
  name: string;
  category: string;
  benefit: string;
  unit: string;
  defaultDose: number;
  minDose: number;
  maxDose: number;
  step: number;
  goals: GoalId[];
  vegan: boolean;
  basePrice: number;
}

export interface BlendItem {
  ingredientId: string;
  dose: number;
}

export const GOALS: Goal[] = [
  {
    id: "energy",
    label: "Steady energy",
    blurb: "Morning lift without the crash",
    accent: "#2F6F5E",
  },
  {
    id: "sleep",
    label: "Deeper sleep",
    blurb: "Wind down and recover overnight",
    accent: "#3D5A80",
  },
  {
    id: "immunity",
    label: "Immune support",
    blurb: "Everyday defense for busy seasons",
    accent: "#4A7C59",
  },
  {
    id: "focus",
    label: "Clear focus",
    blurb: "Stay sharp through long days",
    accent: "#2C5F7A",
  },
  {
    id: "fitness",
    label: "Active recovery",
    blurb: "Muscles, joints, and bounce-back",
    accent: "#1F6B4A",
  },
  {
    id: "skin",
    label: "Skin glow",
    blurb: "Nourish from the inside out",
    accent: "#6B8F71",
  },
];

export const INGREDIENTS: Ingredient[] = [
  {
    id: "vitamin-d3",
    name: "Vitamin D3",
    category: "Vitamin",
    benefit: "Bone health and immune balance",
    unit: "IU",
    defaultDose: 2000,
    minDose: 1000,
    maxDose: 4000,
    step: 500,
    goals: ["immunity", "energy"],
    vegan: false,
    basePrice: 4.5,
  },
  {
    id: "vitamin-b12",
    name: "Vitamin B12",
    category: "Vitamin",
    benefit: "Energy metabolism and nerve health",
    unit: "mcg",
    defaultDose: 500,
    minDose: 250,
    maxDose: 1000,
    step: 250,
    goals: ["energy", "focus"],
    vegan: true,
    basePrice: 3.8,
  },
  {
    id: "magnesium",
    name: "Magnesium Glycinate",
    category: "Mineral",
    benefit: "Relaxation, sleep, and muscle ease",
    unit: "mg",
    defaultDose: 200,
    minDose: 100,
    maxDose: 400,
    step: 50,
    goals: ["sleep", "fitness", "energy"],
    vegan: true,
    basePrice: 5.2,
  },
  {
    id: "omega-3",
    name: "Omega-3 (EPA/DHA)",
    category: "Fatty acid",
    benefit: "Brain, heart, and inflammation support",
    unit: "mg",
    defaultDose: 1000,
    minDose: 500,
    maxDose: 2000,
    step: 250,
    goals: ["focus", "skin", "fitness"],
    vegan: false,
    basePrice: 7.4,
  },
  {
    id: "zinc",
    name: "Zinc Bisglycinate",
    category: "Mineral",
    benefit: "Immune defense and skin repair",
    unit: "mg",
    defaultDose: 15,
    minDose: 10,
    maxDose: 30,
    step: 5,
    goals: ["immunity", "skin"],
    vegan: true,
    basePrice: 3.2,
  },
  {
    id: "ashwagandha",
    name: "Ashwagandha KSM-66",
    category: "Adaptogen",
    benefit: "Stress resilience and calm focus",
    unit: "mg",
    defaultDose: 300,
    minDose: 150,
    maxDose: 600,
    step: 150,
    goals: ["sleep", "focus", "energy"],
    vegan: true,
    basePrice: 6.1,
  },
  {
    id: "vitamin-c",
    name: "Vitamin C",
    category: "Vitamin",
    benefit: "Antioxidant shield and collagen support",
    unit: "mg",
    defaultDose: 500,
    minDose: 250,
    maxDose: 1000,
    step: 250,
    goals: ["immunity", "skin"],
    vegan: true,
    basePrice: 2.9,
  },
  {
    id: "iron",
    name: "Iron Bisglycinate",
    category: "Mineral",
    benefit: "Oxygen delivery and daily stamina",
    unit: "mg",
    defaultDose: 18,
    minDose: 9,
    maxDose: 27,
    step: 9,
    goals: ["energy", "focus"],
    vegan: true,
    basePrice: 4.1,
  },
  {
    id: "l-theanine",
    name: "L-Theanine",
    category: "Amino acid",
    benefit: "Calm alertness without drowsiness",
    unit: "mg",
    defaultDose: 200,
    minDose: 100,
    maxDose: 400,
    step: 100,
    goals: ["focus", "sleep"],
    vegan: true,
    basePrice: 4.6,
  },
  {
    id: "collagen",
    name: "Marine Collagen",
    category: "Protein",
    benefit: "Skin elasticity and joint comfort",
    unit: "g",
    defaultDose: 5,
    minDose: 2.5,
    maxDose: 10,
    step: 2.5,
    goals: ["skin", "fitness"],
    vegan: false,
    basePrice: 8.5,
  },
  {
    id: "probiotics",
    name: "Multi-strain Probiotic",
    category: "Microbiome",
    benefit: "Gut balance that fuels immunity",
    unit: "B CFU",
    defaultDose: 10,
    minDose: 5,
    maxDose: 30,
    step: 5,
    goals: ["immunity", "skin", "energy"],
    vegan: true,
    basePrice: 7.8,
  },
  {
    id: "creatine",
    name: "Creatine Monohydrate",
    category: "Performance",
    benefit: "Strength, power, and recovery",
    unit: "g",
    defaultDose: 3,
    minDose: 2,
    maxDose: 5,
    step: 1,
    goals: ["fitness", "focus"],
    vegan: true,
    basePrice: 5.5,
  },
];

export function getIngredient(id: string): Ingredient | undefined {
  return INGREDIENTS.find((i) => i.id === id);
}

export function recommendBlend(
  goals: GoalId[],
  diet: DietId,
  activity: ActivityId,
  stress: StressId
): BlendItem[] {
  if (goals.length === 0) return [];

  const scored = INGREDIENTS.map((ing) => {
    const overlap = ing.goals.filter((g) => goals.includes(g)).length;
    let score = overlap * 3;
    if (activity === "high" && (ing.id === "creatine" || ing.id === "magnesium"))
      score += 2;
    if (stress !== "calm" && (ing.id === "ashwagandha" || ing.id === "l-theanine"))
      score += 2;
    if (diet === "vegan" && (ing.id === "vitamin-b12" || ing.id === "iron"))
      score += 2;
    if (diet === "vegan" && !ing.vegan) score -= 10;
    if (diet === "vegetarian" && ing.id === "collagen") score -= 10;
    return { ing, score };
  })
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score);

  const picked = scored.slice(0, Math.min(5, Math.max(3, goals.length + 1)));

  return picked.map(({ ing }) => {
    let dose = ing.defaultDose;
    if (activity === "high" && ing.id === "creatine") dose = 5;
    if (stress === "high" && ing.id === "ashwagandha") dose = 600;
    return { ingredientId: ing.id, dose };
  });
}

export function blendPrice(items: BlendItem[]): number {
  const base = 12;
  const extras = items.reduce((sum, item) => {
    const ing = getIngredient(item.ingredientId);
    if (!ing) return sum;
    const ratio = item.dose / ing.defaultDose;
    return sum + ing.basePrice * ratio;
  }, 0);
  return Math.round((base + extras) * 100) / 100;
}

export function formatDose(dose: number, unit: string): string {
  if (Number.isInteger(dose)) return `${dose} ${unit}`;
  return `${dose.toFixed(1)} ${unit}`;
}
