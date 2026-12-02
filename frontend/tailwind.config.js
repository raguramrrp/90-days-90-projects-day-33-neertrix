/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
      },
      colors: {
        neer: {
          bg: '#F3F6FA',
          surface: '#FFFFFF',
          navy: '#0F2942',
          primary: '#1E4D7B',
          teal: '#0F8A9C',
          border: '#DCE4EE',
          muted: '#5B6F84',
          normal: '#15803D',
          attention: '#D97706',
          fault: '#DC2626',
        },
      },
    },
  },
  plugins: [],
};
