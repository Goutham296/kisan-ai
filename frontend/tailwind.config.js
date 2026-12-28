/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          slate: "#0B2528",
          teal: "#003930",
          mint: "#E6F4F0",
        },
        kisan: {
          header: "#0B2528",
          primary: "#003930",
          "primary-container": "#0F5146",
          "primary-tint": "#E6F4F0",
          secondary: "#4D635D",
          "secondary-container": "#CDE5DD",
          surface: "#F8FAF7",
          "surface-lowest": "#FFFFFF",
          "surface-low": "#F2F4F2",
          "surface-mid": "#ECEEEC",
          "on-surface": "#191C1B",
          "on-surface-variant": "#404946",
          outline: "#707976",
          "outline-variant": "#BFC9C5",
          success: "#14532D",
          "success-container": "#DCFCE7",
          warning: "#92400E",
          "warning-container": "#FEF3C7",
          "on-warning-container": "#78350F",
          info: "#075985",
          "info-container": "#E0F2FE",
          "on-info-container": "#0C4A6E",
          error: "#BA1A1A",
          "error-container": "#FFDAD6",
          "on-error-container": "#93000A",
        },
      },
      fontFamily: {
        sans: ['"Noto Sans Telugu"', '"Archivo"', "system-ui", "-apple-system", "sans-serif"],
        display: ['"Archivo"', '"Noto Sans Telugu"', "system-ui", "sans-serif"],
        mono: ['"Spline Sans Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
