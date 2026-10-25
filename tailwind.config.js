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
    // Ensure all status colors, badges and dynamic classes are preserved
    'bg-emerald-500/10', 'text-emerald-400', 'border-emerald-500/30',
    'bg-amber-500/10', 'text-amber-400', 'border-amber-500/30',
    'bg-rose-500/10', 'text-rose-400', 'border-rose-500/30',
    'bg-sky-500/10', 'text-sky-400', 'border-sky-500/30',
    'bg-purple-500/10', 'text-purple-400', 'border-purple-500/30',
    'bg-slate-500/10', 'text-slate-400', 'border-slate-500/30',
    'hidden', 'flex', 'block', 'inline-block', 'grid',
    'border-emerald-500', 'border-amber-500', 'border-rose-500', 'border-sky-500',
    'text-emerald-500', 'text-amber-500', 'text-rose-500', 'text-sky-500',
    'bg-emerald-500', 'bg-amber-500', 'bg-rose-500', 'bg-sky-500'
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['Outfit', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      colors: {
        malt: {
          950: '#06080D',
          900: '#0B0F17',
          850: '#101522',
          800: '#161C2C',
          750: '#1E263A',
          700: '#28334E',
        },
        brand: {
          50: '#ecfdf5',
          400: '#34d399',
          500: '#10b981',
          600: '#059669',
          700: '#047857',
          800: '#065f46',
          900: '#064e3b',
        },
        amber: {
          300: '#fcd34d',
          400: '#fbbf24',
          500: '#f59e0b',
          600: '#d97706',
          700: '#b45309',
        },
        copper: {
          400: '#fb923c',
          500: '#f97316',
          600: '#ea580c',
        }
      }
    }
  },
  plugins: [],
}
