import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// En développement (npm run dev, port 5173), /api est renvoyé vers l'API FastAPI (make app, port 8000).
export default defineConfig({
  base: './',   // chemins relatifs : l'interface marche aussi derrière un préfixe (proxy VSCode d'Onyxia, /proxy/8000/)
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
