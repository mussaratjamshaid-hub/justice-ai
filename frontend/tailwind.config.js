/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#070C17", 900: "#0B1426", 850: "#0F1A30", 800: "#13203A", 700: "#1B2A48", 600: "#26385C", 500: "#3A4D73" },
        coal: { 900: "#121417", 800: "#1A1D22", 700: "#23272E" },
        teal: { 300: "#5EE6D3", 400: "#2DD4BF", 500: "#14B8A6", 600: "#0E9F8E", 700: "#0B7F73" },
        gold: { 200: "#F1E2B5", 300: "#E6CC85", 400: "#D8B566", 500: "#C9A54C", 600: "#A8863A" },
        mist: { 100: "#E8EDF5", 200: "#C9D3E3", 300: "#A3B0C6", 400: "#7D8BA5", 500: "#5B6886" },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["Fraunces", "Georgia", "serif"],
        urdu: ["'Noto Nastaliq Urdu'", "'Noto Naskh Arabic'", "serif"],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(45,212,191,.25), 0 8px 30px -8px rgba(20,184,166,.35)",
        card: "0 1px 0 0 rgba(255,255,255,.04) inset, 0 10px 30px -12px rgba(0,0,0,.6)",
      },
      backgroundImage: {
        "grid-fade": "radial-gradient(ellipse at top, rgba(20,184,166,.12), transparent 60%), radial-gradient(ellipse at bottom right, rgba(201,165,76,.08), transparent 55%)",
      },
      keyframes: {
        shimmer: { "0%": { backgroundPosition: "-400px 0" }, "100%": { backgroundPosition: "400px 0" } },
      },
      animation: { shimmer: "shimmer 1.4s linear infinite" },
    },
  },
  plugins: [],
};
