# VitaMatch

Customize your own nutrition supplements. VitaMatch is a web app that helps you build a personal daily vitamin and supplement blend from your goals, diet, activity, and stress profile.

This project is fully independent — it does not share code, config, or data with any other VitaMatch or healthcare repos.

## Features

- Goal-based recommendations (energy, sleep, immunity, focus, fitness, skin)
- Lifestyle filters for diet, activity, and stress
- Dose-tunable ingredient blend (add, remove, adjust)
- Named monthly pack summary with sample pricing

## Run locally

```bash
npm install
npm run dev -- -p 3847
```

Open [http://localhost:3847](http://localhost:3847).

## Scripts

| Command        | Description              |
| -------------- | ------------------------ |
| `npm run dev`  | Start the Next.js dev server |
| `npm run build`| Production build         |
| `npm run start`| Serve the production build |
| `npm run lint` | Run ESLint               |

## Notes

- Formulas are computed in the browser. Nothing is saved to a server.
- Content is educational sample data, not medical advice.
