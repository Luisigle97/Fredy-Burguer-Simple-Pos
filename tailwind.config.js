/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    "./hostinger-deploy/**/*.html",
    "./hostinger-deploy/**/*.js",
    "./frontend/**/*.html",
    "./frontend/**/*.js"
  ],
  safelist: [
    // Dynamic status badges & table cards injected via JS
    'bg-emerald-500/10', 'bg-emerald-500/15', 'bg-emerald-500/20', 'text-emerald-300', 'text-emerald-400', 'border-emerald-500/30', 'border-emerald-500/40', 'ring-emerald-400/40',
    'bg-cyan-500/10', 'bg-cyan-500/15', 'bg-cyan-500/20', 'text-cyan-300', 'text-cyan-400', 'border-cyan-500/30', 'border-cyan-500/40', 'ring-cyan-400/40',
    'bg-orange-500/10', 'bg-orange-500/15', 'bg-orange-500/20', 'text-orange-300', 'text-orange-400', 'border-orange-500/30', 'border-orange-500/40', 'ring-orange-400/40',
    'bg-amber-500/10', 'bg-amber-500/15', 'bg-amber-500/20', 'text-amber-300', 'text-amber-400', 'border-amber-500/30', 'border-amber-500/40', 'border-amber-500/50', 'ring-amber-400/50',
    'bg-rose-500/10', 'bg-rose-500/15', 'bg-rose-500/20', 'text-rose-300', 'text-rose-400', 'border-rose-500/30', 'border-rose-500/40',
    'bg-indigo-500/10', 'bg-indigo-500/15', 'bg-indigo-500/20', 'text-indigo-300', 'text-indigo-400', 'border-indigo-500/30',
    'bg-slate-500/10', 'bg-slate-500/15', 'text-slate-300', 'text-slate-400', 'border-slate-500/30',
    'animate-pulse', 'ring-2'
  ],
  theme: {
    extend: {
      colors: {
        coastal: {
          50: '#F0FDFA',
          100: '#CCFBF1',
          200: '#99F6E4',
          300: '#5EEAD4',
          400: '#2DD4BF',
          500: '#06B6D4',
          600: '#0891B2',
          700: '#0E7490',
          800: '#0B1D2C',
          900: '#07131E',
          950: '#040B12',
        },
        brand: {
          400: '#FB923C',
          500: '#F97316',
          600: '#EA580C',
          700: '#C2410C',
        },
        sunset: {
          400: '#FACC15',
          500: '#F59E0B',
          600: '#D97706',
        },
        sand: {
          50: '#FFFBEB',
          100: '#FEF3C7',
        }
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['"Outfit"', '"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      }
    }
  },
  plugins: [],
}
